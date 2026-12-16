"""Analyse le fichier d'une mine (Excel ou CSV) et écrit un rapport Excel.

Usage : uv run scripts/analyser_mine.py donnees/entreprise/ma_mine.xlsx
Le modèle à remplir est donnees/modele_import/modele_kuprea.xlsx. Rien n'est envoyé sur Internet.
"""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from classeur_excel import CUIVRE, PARAMETRES, ecrire, feuille, tableau
from minerai_fantome import seuil_pct
from openpyxl import Workbook
from sklearn.linear_model import HuberRegressor

OBLIGATOIRES = [
    "date",
    "mine",
    "minerai_traite_t",
    "teneur_entree_cu_pct",
    "cuivre_produit_t",
    "heures_sans_reseau",
]
ENERGIES = ["energie_reseau_kwh", "energie_diesel_kwh", "energie_solaire_kwh"]
JOURS_MIN, JOURS_COUPES_MIN = 60, 15


class FichierInvalide(ValueError):
    """Le fichier ne peut pas être analysé ; le message explique quoi corriger."""


def lire(chemin):
    """Renvoie les données et les paramètres (valeurs d'exemple si le fichier est un CSV)."""
    chemin = Path(chemin)
    parametres = {cle: valeur for cle, valeur, *_ in PARAMETRES}
    if chemin.suffix.lower() == ".csv":
        return pd.read_csv(chemin), parametres, False
    if chemin.suffix.lower() != ".xlsx":
        raise FichierInvalide("Le fichier doit être au format .xlsx ou .csv.")
    feuilles = pd.read_excel(chemin, sheet_name=None)
    if "donnees" not in feuilles:
        raise FichierInvalide("La feuille « donnees » est absente.")
    if "parametres" not in feuilles:
        return feuilles["donnees"], parametres, False
    p = feuilles["parametres"]
    if not {"parametre", "valeur"} <= set(p.columns):
        raise FichierInvalide("La feuille « parametres » doit avoir « parametre » et « valeur ».")
    lus = dict(zip(p.parametre, pd.to_numeric(p.valeur, errors="coerce"), strict=True))
    for cle in parametres:
        if not np.isfinite(lus.get(cle, np.nan)):
            raise FichierInvalide(f"Paramètre absent ou non numérique : {cle}.")
        parametres[cle] = float(lus[cle])
    return feuilles["donnees"], parametres, True


def verifier(d, p):
    """Contrôle les valeurs ; lève une erreur avec les numéros de ligne du fichier."""
    absentes = [c for c in OBLIGATOIRES if c not in d.columns]
    if absentes:
        raise FichierInvalide(f"Colonnes absentes : {', '.join(absentes)}.")
    d = d.copy()
    for c in ENERGIES:
        if c not in d:
            d[c] = 0.0
    d["date"] = pd.to_datetime(d.date, errors="coerce")
    nombres = [*OBLIGATOIRES[2:], *ENERGIES]
    d[nombres] = d[nombres].apply(pd.to_numeric, errors="coerce")
    d[ENERGIES] = d[ENERGIES].fillna(0)
    controles = {
        "date absente ou illisible": d.date.isna(),
        "mine absente": d.mine.isna(),
        "valeur absente ou non numérique": d[OBLIGATOIRES[2:]].isna().any(axis=1),
        "valeur négative": (d[nombres] < 0).any(axis=1),
        "heures sans réseau au-dessus de 24": d.heures_sans_reseau > 24,
        "teneur au-dessus de 100 %": d.teneur_entree_cu_pct > 100,
        "plus de cuivre produit que de cuivre entré": d.cuivre_produit_t
        > d.minerai_traite_t * d.teneur_entree_cu_pct / 100 * 1.001,
        "ligne en double (même mine, même jour)": d.duplicated(["mine", "date"], keep=False),
    }
    erreurs = []
    for texte, masque in controles.items():
        if masque.any():
            lignes = ", ".join(str(i + 2) for i in np.flatnonzero(masque)[:5])
            erreurs.append(f"{texte} : {int(masque.sum())} ligne(s), par exemple {lignes}")
    if not 0 <= p["part_couts_fixes"] < 1:
        erreurs.append("part_couts_fixes doit être entre 0 et 1")
    for cle in ("prix_cuivre_usd_t", "cout_minerai_usd_t"):
        if p[cle] <= 0:
            erreurs.append(f"{cle} doit être supérieur à 0")
    if erreurs:
        raise FichierInvalide("\n".join(["Corrigez ces points :", *(f"- {e}" for e in erreurs)]))
    d["mine"] = d.mine.astype(str)
    return d.sort_values(["mine", "date"], ignore_index=True)


def perte_par_heure(d):
    """Tonnes perdues par heure sans réseau, avec une tendance dans le temps. Robuste aux écarts."""
    echelle = max(d.minerai_traite_t.mean(), 1)
    temps = (d.date - d.date.min()).dt.days / max((d.date.max() - d.date.min()).days, 1)
    x = np.column_stack([d.heures_sans_reseau, temps])
    m = HuberRegressor(max_iter=500).fit(x, d.minerai_traite_t / echelle)
    return -m.coef_[0] * echelle


def analyser_une_mine(d, p, tirages=200, graine=0):
    jours_coupes = int((d.heures_sans_reseau > 0).sum())
    r = {
        "jours": len(d),
        "jours_avec_coupure": jours_coupes,
        "heures_sans_reseau": d.heures_sans_reseau.sum(),
        "minerai_traite_t": d.minerai_traite_t.sum(),
        "cuivre_produit_t": d.cuivre_produit_t.sum(),
    }
    if len(d) < JOURS_MIN or jours_coupes < JOURS_COUPES_MIN or d.heures_sans_reseau.nunique() < 3:
        besoin = f"il faut {JOURS_MIN} jours dont {JOURS_COUPES_MIN} avec coupure"
        return r | {"conclusion": f"Données insuffisantes : {besoin}"}

    perte = perte_par_heure(d)
    semaines = [g for _, g in d.groupby(d.date.dt.to_period("W"))]
    rng = np.random.default_rng(graine)
    essais = [
        perte_par_heure(
            pd.concat([semaines[i] for i in rng.integers(0, len(semaines), len(semaines))])
        )
        for _ in range(tirages)
    ]
    bas, haut = np.percentile(essais, [2.5, 97.5])
    r |= {"tonnes_perdues_par_heure": perte, "minimum_95": bas, "maximum_95": haut}
    if bas <= 0:
        return r | {
            "conclusion": "Aucune perte nette détectée : l'usine rattrape peut-être son retard"
        }

    perdu = perte * d.heures_sans_reseau.sum()
    disponibilite = r["minerai_traite_t"] / (r["minerai_traite_t"] + perdu)
    cuivre_entre = (d.minerai_traite_t * d.teneur_entree_cu_pct / 100).sum()
    recuperation = r["cuivre_produit_t"] / cuivre_entre
    surcout = d.energie_diesel_kwh.sum() * (
        p["prix_diesel_usd_kwh"] - p["prix_reseau_usd_kwh"]
    ) + d.energie_solaire_kwh.sum() * (p["prix_solaire_usd_kwh"] - p["prix_reseau_usd_kwh"])
    cout, prix = p["cout_minerai_usd_t"], p["prix_cuivre_usd_t"]
    stable = seuil_pct(cout, prix, recuperation)
    reel = seuil_pct(
        cout,
        prix,
        recuperation,
        disponibilite,
        p["part_couts_fixes"],
        surcout / r["minerai_traite_t"],
    )
    return r | {
        "minerai_non_traite_t": perdu,
        "capacite_perdue_pct": 100 * (1 - disponibilite),
        "cuivre_retarde_t": perdu * r["cuivre_produit_t"] / r["minerai_traite_t"],
        "surcout_energie_usd": surcout,
        "seuil_courant_stable_pct": stable,
        "seuil_avec_coupures_pct": reel,
        "hausse_du_seuil_pct": 100 * (reel / stable - 1),
        "conclusion": "Analyse complète",
    }


def analyser(d, p):
    return pd.DataFrame([{"mine": m} | analyser_une_mine(g, p) for m, g in d.groupby("mine")])


def ecrire_rapport(resultats, p, parametres_fournis, chemin):
    wb = Workbook()
    wb.remove(wb.active)
    ws = feuille(wb, "Résultats", "Rapport Kuprea", "Effet des coupures de courant, par mine", 2)
    long = resultats.set_index("mine").T.reset_index(names="indicateur")
    long["indicateur"] = long.indicateur.str.replace("_", " ")
    tableau(ws, long)
    for ligne in ws.iter_rows(min_row=5, min_col=2):
        for c in ligne:
            if isinstance(c.value, float):
                c.number_format = "#,##0" if abs(c.value) >= 100 else "0.00"
    for j in range(len(long.columns)):
        ws.column_dimensions[chr(65 + j)].width = 34
    ws = feuille(wb, "Hypothèses", "Hypothèses utilisées", "À vérifier avant toute décision", 4)
    tableau(ws, pd.DataFrame({"parametre": p.keys(), "valeur": p.values()}))
    ws.column_dimensions["A"].width = 30
    notes = [
        "Les pertes sont estimées par une régression : c'est un lien statistique, pas une preuve.",
        "Le seuil avec coupures ne vaut que si l'usine est le goulot d'étranglement.",
    ]
    if not parametres_fournis:
        notes.insert(
            0, "ATTENTION : valeurs d'exemple, car le fichier ne contient pas de paramètres."
        )
    for i, texte in enumerate(notes, 7 + len(p)):
        ecrire(ws, f"A{i}", texte, couleur=CUIVRE if texte.startswith("ATTENTION") else "667380")
    wb.save(chemin)


def main(arguments=None):
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("fichier", type=Path)
    a.add_argument("--rapport", type=Path, help="par défaut : à côté du fichier d'entrée")
    o = a.parse_args(arguments)
    rapport = o.rapport or o.fichier.with_name(f"rapport_{o.fichier.stem}.xlsx")
    try:
        if not o.fichier.is_file():
            raise FichierInvalide(f"Fichier introuvable : {o.fichier}")
        brut, p, fournis = lire(o.fichier)
        resultats = analyser(verifier(brut, p), p)
    except FichierInvalide as e:
        print(e, file=sys.stderr)
        return 1
    ecrire_rapport(resultats, p, fournis, rapport)
    for r in resultats.itertuples():
        print(f"{r.mine} : {r.conclusion}")
    print(f"Rapport : {rapport}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
