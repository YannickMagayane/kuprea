"""Génère une compagnie minière cuivre-cobalt FICTIVE, du 01/01/2006 au 15/12/2026.

Le territoire, les prix et les résultats sont simulés : aucun lieu ni cours réel.
La vérité terrain est écrite à part (donnees/verite) et n'entre jamais dans la base
DuckDB, pour qu'un modèle ne puisse pas s'entraîner dessus par accident.

Usage : uv run scripts/generer_donnees.py [--graine 42] [--echelle 1.0] [--sortie donnees]
"""

import argparse
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from classeur_excel import ecrire_classeurs
from scipy.ndimage import gaussian_filter

DEBUT = pd.Timestamp("2006-01-01")
FIN = pd.Timestamp("2026-12-15")  # dernier jour inclus
ANNEES = np.arange(DEBUT.year, FIN.year + 1)
N = 250  # zones par côté
PAS = 200.0  # côté d'une zone, en mètres
COTE = N * PAS
ROCHES = np.array(["dolomie", "schiste", "gres", "granite", "quartzite"])
FOND_CU = np.array([45.0, 60.0, 25.0, 15.0, 12.0])  # ppm naturels par roche
FOND_CO = np.array([18.0, 25.0, 9.0, 6.0, 4.0])
AFFINITE = np.array([2.2, 1.6, 0.2, -2.0, -1.2])  # affinité avec le minerai
MINES = {"MINE_A": 2008, "MINE_B": 2012, "MINE_C": 2017}
CAMIONS_PAR_MINE = 24
INTERVALLE = 1.5  # longueur d'un échantillon de carotte, en mètres
COMPOSITE = 4  # intervalles consécutifs exigés (6 m)
COUT_TONNE = 46.0  # coût extraction + traitement en 2006, $/t
PAR_JOUR = 1440  # mesures d'usine par jour (une par minute)
EPAISSEUR_MIN = INTERVALLE * COMPOSITE

# Effet des coupures de courant sur l'usine. HYPOTHÈSES de simulation, sauf mention contraire.
INTENSITE_COUPURES = {"MINE_A": 1.0, "MINE_B": 2.0, "MINE_C": 3.0}  # réseaux plus ou moins fiables
CAPACITE_PAR_TRAJET = 56.0  # t/jour traitables par trajet quotidien moyen (22 400 t/j pour 400)
PILE_JOURS = 3.0  # taille maximale de la pile d'attente, en jours de capacité
REPRISE_MIN = 60.0  # montée en régime linéaire après le retour du courant, en minutes
PERTE_REPRISE = 0.045  # récupération perdue au redémarrage ; ordre de grandeur d'un incident à
# Mufulira (95,5 % -> 91 %, SAIMM, https://www.saimm.co.za/Journal/v101n07p367.pdf)
TAU_REPRISE_MIN = 60.0  # vitesse de retour à la récupération normale, en minutes

# Secours électrique : (mine, type, première année, part de l'usine alimentée). HYPOTHÈSES.
# Le solaire est donné à midi ; sa batterie stabilise le réseau interne mais ne couvre pas la nuit.
SECOURS = [
    ("MINE_A", "diesel", 2008, 0.50),
    ("MINE_B", "diesel", 2012, 0.40),
    ("MINE_B", "solaire", 2020, 0.35),
    ("MINE_C", "diesel", 2022, 0.30),
]
DEMARRAGE_DIESEL_MIN = 10.0  # délai avant que les générateurs prennent la charge

SOLS_AN, FORAGES_AN, TRAJETS_JOUR = 80_000, 1_000, 400

# Ordre physique des tables : accélère les filtres (statistiques min/max par bloc DuckDB)
TRI = {
    "zones": "zone_id",
    "marche_mensuel": "mois",
    "echantillons_sol": "zone_id, date_prelevement",
    "forages": "zone_id, date_forage",
    "carottes": "forage_id, de_m",
    "decisions": "zone_id, annee",
    "camions": "mine, horodatage",
    "usine_minute": "mine, horodatage",
    "pannes": "mine, horodatage",
    "secours_electrique": "mine, annee_installation",
}
CATEGORIES = {
    "zones": ["type_roche"],
    "forages": ["resultat"],
    "decisions": ["decision"],
    "camions": ["mine", "camion_id", "destination"],
    "usine_minute": ["mine"],
    "pannes": ["mine", "equipement"],
    "secours_electrique": ["mine", "type_secours"],
}


def part_annee(an):
    """Nombre de jours simulés dans l'année (2026 est incomplète)."""
    return (min(pd.Timestamp(f"{an}-12-31"), FIN) - pd.Timestamp(f"{an}-01-01")).days + 1


def dates_hasard(rng, an, n):
    return pd.Timestamp(f"{an}-01-01") + pd.to_timedelta(
        rng.integers(0, part_annee(an), n), unit="D"
    )


def champ(rng, lissage):
    """Champ spatial lisse, centré et réduit."""
    c = gaussian_filter(rng.normal(size=(N, N)), lissage)
    return ((c - c.mean()) / c.std()).ravel()


def distance_lignes(rng, x, y, n):
    """Distance minimale à n droites aléatoires (failles ou routes)."""
    d = np.full(x.shape, np.inf)
    for _ in range(n):
        px, py = rng.uniform(0, COTE, 2)
        a = rng.uniform(0, np.pi)
        d = np.minimum(d, np.abs((x - px) * np.sin(a) - (y - py) * np.cos(a)))
    return d


def creer_territoire(rng):
    g = (np.arange(N) + 0.5) * PAS
    x, y = (m.ravel() for m in np.meshgrid(g, g, indexing="ij"))
    f = champ(rng, 14)
    rang = np.digitize(f, np.quantile(f, [0.22, 0.45, 0.68, 0.86]))
    return pd.DataFrame(
        {
            "zone_id": np.arange(N * N, dtype="int32"),
            "x_m": x,
            "y_m": y,
            "code_roche": np.array([0, 1, 2, 4, 3])[rang],
            "distance_faille_m": distance_lignes(rng, x, y, 14),
            "distance_route_m": distance_lignes(rng, x, y, 7),
            "couverture_m": np.clip(22 + 18 * champ(rng, 10), 0, 90),
            "altitude_m": 1250 + 90 * champ(rng, 18),
            "gravimetrie_mgal": champ(rng, 12),
            "magnetisme_nt": 60 * champ(rng, 6),
            "insecurite": ((champ(rng, 22) + 2.5) / 5).clip(0, 1),
        }
    )


def creer_gisements(rng, t, n=170):
    logit = AFFINITE[t.code_roche] + 2.0 * np.exp(-t.distance_faille_m / 900)
    p = np.exp(1.3 * logit).to_numpy()
    c = t.iloc[rng.choice(len(t), n, replace=False, p=p / p.sum())]
    return pd.DataFrame(
        {
            "gisement_id": np.arange(n),
            "x_m": c.x_m.to_numpy() + rng.uniform(-90, 90, n),
            "y_m": c.y_m.to_numpy() + rng.uniform(-90, 90, n),
            "grand_axe_m": rng.lognormal(6.0, 0.45, n).clip(180, 1300),
            "rapport_axes": rng.uniform(0.3, 0.8, n),
            "angle_rad": rng.uniform(0, np.pi, n),
            "cu_pct": rng.lognormal(0.55, 0.5, n).clip(0.5, 6),
            "co_pct": rng.lognormal(-1.6, 0.6, n).clip(0.02, 1.2),
            "toit_m": rng.gamma(2.2, 55, n).clip(5, 420),
            "epaisseur_m": rng.lognormal(3.2, 0.45, n).clip(8, 110),
        }
    )


def minerai_au_point(x, y, gis):
    """Teneurs, toit et épaisseur du meilleur gisement sous chaque point."""
    n = len(x)
    cu, co, toit, ep = np.zeros(n), np.zeros(n), np.full(n, np.nan), np.zeros(n)
    for g in gis.itertuples():
        dx, dy = x - g.x_m, y - g.y_m
        u = (dx * np.cos(g.angle_rad) + dy * np.sin(g.angle_rad)) / g.grand_axe_m
        v = (dy * np.cos(g.angle_rad) - dx * np.sin(g.angle_rad)) / (g.grand_axe_m * g.rapport_axes)
        r2 = u * u + v * v
        declin = 1 - 0.6 * r2
        m = (r2 < 1) & (g.cu_pct * declin > cu)
        cu[m], co[m], toit[m] = g.cu_pct * declin[m], g.co_pct * declin[m], g.toit_m
        ep[m] = g.epaisseur_m * np.sqrt(1 - 0.8 * r2[m])
    return cu, co, toit, ep


def creer_marche(rng):
    """Prix mensuels simulés : ce ne sont PAS des cours historiques."""
    mois = pd.date_range(DEBUT, FIN, freq="MS")
    k = len(mois)
    bruit = np.zeros(k)
    for i in range(1, k):
        bruit[i] = 0.93 * bruit[i - 1] + rng.normal(0, 0.05)
    cu = np.exp(np.linspace(np.log(5600), np.log(9300), k) + bruit)
    cout = COUT_TONNE * 1.012 ** (np.arange(k) / 12) * np.exp(rng.normal(0, 0.015, k))
    recup = np.linspace(0.80, 0.84, k)
    return pd.DataFrame(
        {
            "mois": mois,
            "prix_cuivre_usd_t": cu.round(0),
            "prix_cobalt_usd_t": (cu * np.exp(rng.normal(1.4, 0.12, k))).round(0),
            "cout_minerai_usd_t": cout.round(2),
            "recuperation_prevue": recup.round(4),
            "teneur_coupure_cu_pct": (100 * cout / (cu * recup)).round(3),
        }
    )


def coupure_annuelle(marche):
    return marche.groupby(marche.mois.dt.year).teneur_coupure_cu_pct.mean()


def poids_exploration(t, annee):
    """Biais d'observation : près des routes et des zones sûres d'abord."""
    portee = 1200 + 260 * (annee - ANNEES[0])
    return np.exp(-t.distance_route_m.to_numpy() / portee - 1.6 * t.insecurite.to_numpy())


def points_dans_zones(rng, t, z):
    h = PAS / 2
    return (
        t.x_m.to_numpy()[z] + rng.uniform(-h, h, len(z)),
        t.y_m.to_numpy()[z] + rng.uniform(-h, h, len(z)),
    )


def creer_sols(rng, t, gis, n_an):
    blocs = []
    for an in ANNEES:
        n = int(n_an * part_annee(an) / 365)
        p = poids_exploration(t, an)
        z = rng.choice(len(t), n, p=p / p.sum())
        x, y = points_dans_zones(rng, t, z)
        cu, co, toit, _ = minerai_au_point(x, y, gis)
        # Une couverture épaisse ou un gisement profond masque le signal en surface
        signal = np.exp(-t.couverture_m.to_numpy()[z] / 18 - np.nan_to_num(toit) / 140)
        roche = t.code_roche.to_numpy()[z]
        lot = rng.integers(0, 60, n)
        biais = rng.normal(1, 0.04, 60)[lot]
        ppm_cu = (FOND_CU[roche] * rng.lognormal(0, 0.45, n) + 900 * cu * signal) * biais
        ppm_co = (FOND_CO[roche] * rng.lognormal(0, 0.5, n) + 1500 * co * signal) * biais
        ppm_cu[rng.random(n) < 0.015] = np.nan  # analyses perdues
        ppm_co[rng.random(n) < 0.02] = np.nan
        blocs.append(
            pd.DataFrame(
                {
                    "date_prelevement": dates_hasard(rng, an, n),
                    "zone_id": z.astype("int32"),
                    "x_m": x.round(1).astype("float32"),
                    "y_m": y.round(1).astype("float32"),
                    "profondeur_cm": rng.integers(15, 80, n).astype("int16"),
                    "cuivre_ppm": ppm_cu.round(1).astype("float32"),
                    "cobalt_ppm": ppm_co.round(1).astype("float32"),
                    "ph_sol": rng.normal(5.6, 0.5, n).round(2).astype("float32"),
                    "lot_laboratoire": (an * 100 + lot).astype("int32"),
                }
            )
        )
    s = pd.concat(blocs, ignore_index=True)
    s.insert(0, "echantillon_id", np.arange(len(s), dtype="int32"))
    return s


def meilleur_composite(teneur, trou, n_trous):
    """Meilleure moyenne sur 6 m consécutifs dans chaque trou."""
    cumul = np.concatenate([[0], np.cumsum(teneur)])
    moyenne = (cumul[COMPOSITE:] - cumul[:-COMPOSITE]) / COMPOSITE
    meme_trou = trou[: len(moyenne)] == trou[COMPOSITE - 1 :]
    resultat = np.zeros(n_trous)
    np.maximum.at(resultat, trou[: len(moyenne)][meme_trou], moyenne[meme_trou])
    return resultat


def creer_forages(rng, t, gis, sols, marche, n_an):
    """Simule ciblage, carottage, résultat et abandon, année par année."""
    coupure = coupure_annuelle(marche)
    fond = FOND_CU[t.code_roche]
    roche_zone = t.code_roche.to_numpy()
    annee_sol = sols.date_prelevement.dt.year.to_numpy()
    somme, compte = np.zeros(len(t)), np.zeros(len(t))
    ouverte = np.ones(len(t), bool)  # ni découverte ni abandonnée
    n_trous = np.zeros(len(t), int)
    colliers, carottes, decisions = [], [], []
    id0 = 0
    for an in ANNEES:
        n = int(n_an * part_annee(an) / 365)
        s = sols[(annee_sol == an) & sols.cuivre_ppm.notna()]
        np.add.at(somme, s.zone_id.to_numpy(), np.log(s.cuivre_ppm.to_numpy(dtype=float)))
        np.add.at(compte, s.zone_id.to_numpy(), 1)
        anomalie = np.where(compte > 0, somme / np.maximum(compte, 1) - np.log(fond), 0)
        p = np.exp(1.5 * anomalie.clip(-1, 3)) * poids_exploration(t, an) * ouverte * (compte > 0)
        z = rng.choice(len(t), n, p=p / p.sum())
        x, y = points_dans_zones(rng, t, z)
        nb = np.ceil(rng.lognormal(5.05, 0.45, n).clip(45, 520) / INTERVALLE).astype(int)
        prof = nb * INTERVALLE
        cu, co, toit, ep = minerai_au_point(x, y, gis)
        ids = np.arange(id0, id0 + n, dtype="int32")
        id0 += n

        trou = np.repeat(np.arange(n), nb)
        de = (np.arange(len(trou)) - np.repeat(np.cumsum(nb) - nb, nb)) * INTERVALLE
        milieu = de + INTERVALLE / 2
        dedans = (milieu >= toit[trou]) & (milieu <= (toit + ep)[trou])
        bruit = rng.lognormal(0, 0.28, len(trou))
        roche = roche_zone[z][trou]
        a_cu = np.where(dedans, cu[trou], FOND_CU[roche] / 1e4) * bruit
        a_co = np.where(dedans, co[trou], FOND_CO[roche] / 1e4) * bruit
        meilleur = meilleur_composite(a_cu, trou, n)
        succes = meilleur >= coupure[an]

        colliers.append(
            pd.DataFrame(
                {
                    "forage_id": ids,
                    "date_forage": dates_hasard(rng, an, n),
                    "zone_id": z.astype("int32"),
                    "x_m": x.round(1).astype("float32"),
                    "y_m": y.round(1).astype("float32"),
                    "profondeur_m": prof.astype("float32"),
                    "cout_usd": (prof * rng.normal(185, 18, n) * 1.02 ** (an - ANNEES[0])).round(0),
                    "meilleur_composite_cu_pct": meilleur.round(4),
                    "coupure_annee_cu_pct": round(float(coupure[an]), 4),
                    "resultat": np.where(succes, "mineralise", "sterile"),
                }
            )
        )
        a_cu[rng.random(len(trou)) < 0.01] = np.nan
        carottes.append(
            pd.DataFrame(
                {
                    "forage_id": ids[trou],
                    "de_m": de.astype("float32"),
                    "a_m": (de + INTERVALLE).astype("float32"),
                    "cuivre_pct": a_cu.round(4).astype("float32"),
                    "cobalt_pct": a_co.round(4).astype("float32"),
                    "recuperation_carotte_pct": rng.normal(93, 5, len(trou))
                    .clip(40, 100)
                    .round(1)
                    .astype("float32"),
                }
            )
        )

        np.add.at(n_trous, z, 1)
        trouve = np.unique(z[succes])
        echec = np.setdiff1d(np.unique(z), trouve)
        # Plus il y a de trous stériles, plus l'abandon est probable
        abandon = echec[rng.random(len(echec)) < 1 - 0.45 ** n_trous[echec]]
        ouverte[trouve] = False
        ouverte[abandon] = False
        for zones, nom in ((trouve, "decouverte"), (abandon, "abandon")):
            decisions.append(
                pd.DataFrame(
                    {
                        "zone_id": zones.astype("int32"),
                        "annee": np.int16(an),
                        "decision": nom,
                        "nombre_forages": n_trous[zones].astype("int16"),
                        "coupure_annee_cu_pct": round(float(coupure[an]), 4),
                    }
                )
            )
    return tuple(pd.concat(v, ignore_index=True) for v in (colliers, carottes, decisions))


def creer_verite(t, gis, forages, decisions, marche):
    """Réponse cachée : quelles zones abandonnées contenaient du minerai, et pourquoi."""
    n = len(t)
    mieux = [np.zeros(n), np.zeros(n), np.full(n, np.nan), np.zeros(n)]
    for dx in (-80, -40, 0, 40, 80):
        for dy in (-80, -40, 0, 40, 80):
            pt = minerai_au_point(t.x_m.to_numpy() + dx, t.y_m.to_numpy() + dy, gis)
            m = pt[0] > mieux[0]
            for a, b in zip(mieux, pt, strict=True):
                a[m] = b[m]
    cu, co, toit, ep = mieux
    coupure_fin = marche.teneur_coupure_cu_pct.tail(12).mean()
    v = pd.DataFrame(
        {
            "zone_id": t.zone_id,
            "cu_vrai_pct": cu.round(4),
            "co_vrai_pct": co.round(4),
            "toit_m": toit.round(1),
            "epaisseur_m": ep.round(1),
            "rentable_aujourdhui": (cu >= coupure_fin) & (ep >= EPAISSEUR_MIN),
        }
    )
    abandons = decisions[decisions.decision == "abandon"].set_index("zone_id").annee
    v["annee_abandon"] = v.zone_id.map(abandons)
    v["faux_sterile"] = v.annee_abandon.notna() & v.rentable_aujourdhui

    _, _, toit_f, ep_f = minerai_au_point(
        forages.x_m.to_numpy(dtype=float), forages.y_m.to_numpy(dtype=float), gis
    )
    utile = np.minimum(ep_f, EPAISSEUR_MIN)
    f = pd.DataFrame(
        {
            "zone_id": forages.zone_id,
            "recoupe": forages.meilleur_composite_cu_pct >= coupure_fin,
            "court": forages.profondeur_m.to_numpy() < np.nan_to_num(toit_f + utile),
            "sur_gisement": ~np.isnan(toit_f),
        }
    )
    f = f.groupby("zone_id").any().reindex(v.zone_id, fill_value=False)
    v["cause"] = np.select(
        [~v.faux_sterile, f.recoupe.to_numpy(), f.court.to_numpy(), f.sur_gisement.to_numpy()],
        ["aucune", "prix_trop_bas", "forage_trop_court", "teneur_locale_faible"],
        default="forage_a_cote",
    )
    return v


def simuler_coupures(rng, nj, pluie, intensite=1.0):
    """Coupures de courant continues, de 20 minutes à 5 heures."""
    coupe = np.zeros(nj * PAR_JOUR, bool)
    for jour, nombre in enumerate(rng.poisson(intensite * np.where(pluie, 0.9, 0.4))):
        for _ in range(nombre):
            debut = jour * PAR_JOUR + rng.integers(0, PAR_JOUR)
            coupe[debut : debut + int(rng.integers(20, 301) * PAR_JOUR / 1440)] = True
    return coupe.reshape(nj, PAR_JOUR)


def minutes_depuis_retour(coupe):
    """Minutes écoulées depuis le retour du courant (infini si aucune coupure avant)."""
    i = np.arange(coupe.size)
    derniere = np.maximum.accumulate(np.where(coupe.ravel(), i, -1))
    ecoule = np.where(derniere >= 0, (i - derniere) * 1440 / PAR_JOUR, np.inf)
    return ecoule.reshape(coupe.shape)


def part_secours(mine, an, coupe):
    """Part de l'usine alimentée par le solaire et par le diesel, minute par minute.

    Le solaire produit aussi quand le réseau fonctionne. Le diesel ne sert que pendant une
    coupure, après son délai de démarrage, et complète le solaire.
    """
    installe = {t: p for m, t, debut, p in SECOURS if m == mine and an >= debut}
    heure = np.arange(PAR_JOUR) * 24 / PAR_JOUR
    soleil = np.clip(np.sin(np.pi * (heure - 6) / 12), 0, None)
    solaire = np.broadcast_to(installe.get("solaire", 0.0) * soleil, coupe.shape)
    pret = minutes_depuis_retour(~coupe) > DEMARRAGE_DIESEL_MIN
    diesel = np.where(coupe & pret, installe.get("diesel", 0.0), 0.0)
    return solaire, np.minimum(diesel, 1 - solaire)


def regime_usine(coupe, secours):
    """Part de l'usine en marche et part des lignes perturbées par un redémarrage.

    Pendant une coupure, seules les lignes secourues tournent. Au retour du courant, les autres
    remontent en régime.
    """
    ecoule = minutes_depuis_retour(coupe)
    i = np.arange(coupe.size)
    derniere = np.maximum.accumulate(np.where(coupe.ravel(), i, -1))
    avant = np.where(derniere >= 0, secours.ravel()[derniere], 1.0).reshape(coupe.shape)
    remontee = avant + (1 - avant) * np.minimum(ecoule / REPRISE_MIN, 1)
    marche = np.where(coupe, secours, remontee)
    perturbe = np.where(coupe, 0.0, (1 - avant) * np.exp(-ecoule / TAU_REPRISE_MIN))
    return marche, perturbe


def alimenter_usine(tonnes, teneur, rep, candidat, capacite, pile_max, stock):
    """File d'attente camions -> pile -> usine, jour par jour.

    Un camion est détourné quand la pile est pleine. La pile est supposée bien mélangée.
    Renvoie les camions acceptés, les tonnes et la teneur traitées par jour, et la pile finale
    (tonnes, métal en t.%).
    """
    accepte = np.zeros(len(tonnes), bool)
    traite, ten_jour = np.zeros(len(capacite)), np.zeros(len(capacite))
    limites = np.searchsorted(rep, np.arange(len(capacite) + 1))
    pile, metal = stock
    for j, cap in enumerate(capacite):
        idx = np.arange(limites[j], limites[j + 1])
        idx = idx[candidat[idx]]
        idx = idx[pile + np.cumsum(tonnes[idx]) <= pile_max + cap]
        accepte[idx] = True
        pile += tonnes[idx].sum()
        metal += (tonnes[idx] * teneur[idx]).sum()
        traite[j] = min(pile, cap)
        ten_jour[j] = metal / pile if pile > 0 else 0.0
        pile -= traite[j]
        metal -= traite[j] * ten_jour[j]
    return accepte, traite, ten_jour, (pile, metal)


def exploitation_annee(rng, mine, rang, debut, an, coupure, trajets_jour, stock=(0.0, 0.0)):
    """Un an d'une mine : camions, usine et pannes, puis la pile d'attente au 31 décembre."""
    nj = part_annee(an)
    jours = pd.date_range(f"{an}-01-01", periods=nj, freq="D")
    age = an - debut + np.arange(nj) / 365.25
    pluie = np.isin(jours.month, [11, 12, 1, 2, 3])
    n = rng.poisson(trajets_jour * np.where(pluie, 0.85, 1.08)).clip(1)
    rep = np.repeat(np.arange(nj), n)
    m = len(rep)
    ordre = np.arange(m) - np.repeat(np.cumsum(n) - n, n)
    secondes = ((ordre + rng.random(m)) / n[rep] * 86400).astype(int)
    dist = (2.2 + 0.12 * age[rep] + rng.normal(0, 0.2, m)).clip(0.8)
    tonnes = rng.normal(91, 6, m).clip(50, 110).round(1)
    teneur = (2.9 - 0.25 * rang) * np.exp(-0.035 * age[rep]) * rng.lognormal(0, 0.22, m)
    candidat = (rng.random(m) < 0.62) & (teneur >= coupure)

    forme = (nj, PAR_JOUR)
    coupe = simuler_coupures(rng, nj, pluie, INTENSITE_COUPURES[mine] * rng.lognormal(0, 0.25))
    solaire, diesel = part_secours(mine, an, coupe)
    marche, perturbe = regime_usine(coupe, solaire + diesel)
    capacite_max = CAPACITE_PAR_TRAJET * trajets_jour
    possible = capacite_max / PAR_JOUR * marche * rng.gamma(30, 1 / 30, forme)
    capacite = possible.sum(axis=1)
    vers_usine, traite, ten_jour, stock = alimenter_usine(
        tonnes, teneur, rep, candidat, capacite, PILE_JOURS * capacite_max, stock
    )
    duree = (9 + dist * 5.2) * np.where(pluie[rep], 1.18, 1.0) * rng.lognormal(0, 0.12, m)
    camions = pd.DataFrame(
        {
            "horodatage": jours[rep] + pd.to_timedelta(secondes, unit="s"),
            "mine": mine,
            "camion_id": np.char.add(
                f"{mine[-1]}", np.char.zfill((np.arange(m) % CAMIONS_PAR_MINE + 1).astype(str), 2)
            ),
            "tonnes": tonnes.astype("float32"),
            "teneur_estimee_cu_pct": teneur.round(3).astype("float32"),
            "distance_km": dist.round(2).astype("float32"),
            "duree_min": duree.round(1).astype("float32"),
            "carburant_l": (dist * 8.2 * rng.normal(1, 0.08, m)).round(1).astype("float32"),
            "destination": np.where(vers_usine, "usine", "sterile_ou_stock"),
        }
    )

    debit = possible * np.divide(traite, capacite, out=np.zeros(nj), where=capacite > 0)[:, None]
    acide = rng.normal(28, 4, forme).clip(10, 50)
    recup = 0.80 + 0.0025 * (acide - 28) + 0.003 * age[:, None] + rng.normal(0, 0.015, forme)
    recup -= PERTE_REPRISE * perturbe
    recup = recup.clip(0.5, 0.95)
    ten = ten_jour[:, None] * rng.normal(1, 0.04, forme)
    arret = debit == 0
    energie = debit * rng.normal(36, 3, forme)
    # Part de chaque source dans l'énergie réellement consommée
    source = np.divide(1.0, marche, out=np.zeros(forme), where=marche > 0)
    kwh_solaire = energie * np.minimum(solaire * source, 1)
    kwh_diesel = energie * np.minimum(diesel * source, 1)
    usine = pd.DataFrame(
        {
            "horodatage": pd.date_range(
                jours[0], periods=nj * PAR_JOUR, freq=f"{1440 // PAR_JOUR}min"
            ),
            "mine": mine,
            "alimentation_t": debit.ravel().round(3).astype("float32"),
            "teneur_entree_cu_pct": np.where(arret, np.nan, ten).ravel().round(3).astype("float32"),
            "acide_kg_t": np.where(arret, np.nan, acide).ravel().round(1).astype("float32"),
            "recuperation_cu": np.where(arret, np.nan, recup).ravel().round(4).astype("float32"),
            "cuivre_produit_t": (debit * ten / 100 * recup).ravel().round(4).astype("float32"),
            "energie_kwh": energie.ravel().round(1).astype("float32"),
            "energie_diesel_kwh": kwh_diesel.ravel().round(1).astype("float32"),
            "energie_solaire_kwh": kwh_solaire.ravel().round(1).astype("float32"),
            "coupure_courant": coupe.ravel(),
        }
    )

    k = rng.poisson(1.1 * nj)
    pannes = pd.DataFrame(
        {
            "horodatage": jours[0] + pd.to_timedelta(rng.integers(0, nj * 86400, k), unit="s"),
            "mine": mine,
            "equipement": rng.choice(
                ["camion", "pelle", "concasseur", "pompe", "convoyeur"],
                k,
                p=[0.45, 0.15, 0.12, 0.18, 0.10],
            ),
            "arret_h": rng.lognormal(1.2, 0.9, k).round(1).astype("float32"),
            "cout_usd": rng.lognormal(7.8, 1.0, k).round(0),
        }
    )
    return {"camions": camions, "usine_minute": usine, "pannes": pannes}, stock


def ecrire_exploitation(rng, dossier, marche, trajets_jour):
    """Écrit mine par mine et année par année pour limiter la mémoire utilisée."""
    coupure = coupure_annuelle(marche)
    ecrivains = {}
    try:
        for rang, (mine, debut) in enumerate(MINES.items()):
            stock = (0.0, 0.0)
            for an in range(debut, ANNEES[-1] + 1):
                blocs, stock = exploitation_annee(
                    rng, mine, rang, debut, an, coupure[an], trajets_jour, stock
                )
                for nom, d in blocs.items():
                    bloc = pa.Table.from_pandas(d, preserve_index=False)
                    if nom not in ecrivains:
                        ecrivains[nom] = pq.ParquetWriter(
                            dossier / f"{nom}.parquet", bloc.schema, compression="zstd"
                        )
                    ecrivains[nom].write_table(bloc)
    finally:
        for e in ecrivains.values():
            e.close()


def creer_base(sortie):
    """Base DuckDB compacte : types réduits, catégories, tri physique et résumés."""
    base = sortie / "kuprea.duckdb"
    base.unlink(missing_ok=True)
    with duckdb.connect(str(base)) as con:
        con.execute("SET memory_limit='3GB'")
        for nom, tri in TRI.items():
            chemin = str(sortie / "brutes" / f"{nom}.parquet").replace("'", "''")
            source = f"read_parquet('{chemin}')"
            remplace = []
            for col in CATEGORIES.get(nom, []):
                con.execute(
                    f"CREATE TYPE {nom}_{col} AS ENUM (SELECT DISTINCT {col} FROM {source} "
                    f"ORDER BY {col})"
                )
                remplace.append(f"{col}::{nom}_{col} AS {col}")
            colonnes = f"* REPLACE ({', '.join(remplace)})" if remplace else "*"
            con.execute(f"CREATE TABLE {nom} AS SELECT {colonnes} FROM {source} ORDER BY {tri}")
        con.execute(f"""
            CREATE TABLE production_jour AS
            WITH c AS (
                SELECT mine::VARCHAR AS mine, horodatage::DATE AS jour, count(*) AS trajets,
                       sum(tonnes) AS tonnes_transportees,
                       sum(tonnes) FILTER (destination = 'usine') AS tonnes_usine,
                       sum(carburant_l) AS carburant_l
                FROM camions GROUP BY ALL),
            u AS (
                SELECT mine::VARCHAR AS mine, horodatage::DATE AS jour,
                       sum(alimentation_t) AS alimentation_t,
                       sum(cuivre_produit_t) AS cuivre_produit_t,
                       sum(energie_kwh) AS energie_kwh,
                       sum(energie_diesel_kwh) AS energie_diesel_kwh,
                       sum(energie_solaire_kwh) AS energie_solaire_kwh,
                       count(*) FILTER (coupure_courant) * 24.0 / {PAR_JOUR} AS heures_sans_courant
                FROM usine_minute GROUP BY ALL)
            SELECT * FROM c JOIN u USING (mine, jour) ORDER BY mine, jour""")
        con.execute("""
            CREATE TABLE resume_zone AS
            WITH s AS (
                SELECT zone_id, count(*) AS n_sols, median(cuivre_ppm) AS cu_ppm_median,
                       max(cuivre_ppm) AS cu_ppm_max, median(cobalt_ppm) AS co_ppm_median
                FROM echantillons_sol GROUP BY zone_id),
            f AS (
                SELECT zone_id, count(*) AS n_forages, max(profondeur_m) AS profondeur_max_m,
                       max(meilleur_composite_cu_pct) AS meilleur_composite_cu_pct,
                       sum(cout_usd) AS cout_forages_usd
                FROM forages GROUP BY zone_id)
            SELECT z.*, coalesce(n_sols, 0) AS n_sols, cu_ppm_median, cu_ppm_max, co_ppm_median,
                   coalesce(n_forages, 0) AS n_forages, profondeur_max_m,
                   meilleur_composite_cu_pct, coalesce(cout_forages_usd, 0) AS cout_forages_usd,
                   d.decision, d.annee AS annee_decision
            FROM zones z LEFT JOIN s USING (zone_id) LEFT JOIN f USING (zone_id)
                 LEFT JOIN decisions d USING (zone_id)
            ORDER BY z.zone_id""")
        con.execute("ANALYZE")
        noms = [*TRI, "production_jour", "resume_zone"]
        comptes = {n: con.execute(f"SELECT count(*) FROM {n}").fetchone()[0] for n in noms}
    return comptes


def generer(sortie, graine=42, echelle=1.0):
    rng = np.random.default_rng(graine)
    brutes, dossier_verite = sortie / "brutes", sortie / "verite"
    brutes.mkdir(parents=True, exist_ok=True)
    dossier_verite.mkdir(parents=True, exist_ok=True)

    t = creer_territoire(rng)
    gis = creer_gisements(rng, t)
    marche = creer_marche(rng)
    sols = creer_sols(rng, t, gis, SOLS_AN * echelle)
    forages, carottes, decisions = creer_forages(rng, t, gis, sols, marche, FORAGES_AN * echelle)
    verite = creer_verite(t, gis, forages, decisions, marche)
    zones = t.assign(type_roche=ROCHES[t.code_roche]).drop(columns="code_roche").round(2)
    tables = {
        "zones": zones,
        "marche_mensuel": marche,
        "echantillons_sol": sols,
        "forages": forages,
        "carottes": carottes,
        "decisions": decisions,
        "secours_electrique": pd.DataFrame(
            SECOURS, columns=["mine", "type_secours", "annee_installation", "part_usine"]
        ),
    }
    for nom, d in tables.items():
        d.to_parquet(brutes / f"{nom}.parquet", index=False, compression="zstd")
    verite.to_parquet(dossier_verite / "verite_zones.parquet", index=False)
    gis.to_parquet(dossier_verite / "gisements.parquet", index=False)
    del tables, sols, carottes

    ecrire_exploitation(rng, brutes, marche, TRAJETS_JOUR * echelle)
    comptes = creer_base(sortie)
    ecrire_classeurs(sortie)
    return comptes, verite


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--graine", type=int, default=42)
    a.add_argument("--echelle", type=float, default=1.0)
    a.add_argument("--sortie", type=Path, default=Path(__file__).parents[1] / "donnees")
    o = a.parse_args()
    comptes, verite = generer(o.sortie, o.graine, o.echelle)
    for nom, n in comptes.items():
        print(f"{nom:18s} {n:>12,}")
    print(f"{'TOTAL':18s} {sum(comptes.values()):>12,}")
    print("\nZones abandonnées :", int(verite.annee_abandon.notna().sum()))
    print("Faux stériles     :", int(verite.faux_sterile.sum()))
    print(verite[verite.faux_sterile].cause.value_counts().to_string())
