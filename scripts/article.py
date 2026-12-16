"""Prépare l'article : figures, tableaux et chiffres (LaTeX) tirés de resultats/*.json.

Usage : uv run scripts/article.py [--pdf]   (--pdf compile aussi les deux versions avec latexmk)
"""

import argparse
import subprocess
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from resultats import charger

DOSSIER = Path(__file__).parents[1] / "article"
BLEU, ORANGE, VERT, GRIS, ENCRE = "#257de0", "#f47230", "#00b894", "#aab2b9", "#17202a"
KUPREA, REGLE = "Kuprea (adaptative)", "Même jour du mois (12 mois)"
BOOSTING, MAXIMUM = "Boosting (autres distributeurs)", "Maximum possible"
SEMAINE = "Même jour de la semaine"
HORAIRE, FIXE = "Fréquence par heure (60 jours)", "Meilleur cycle fixé avant le test"
LOCAL = "Boosting (historique local)"
EN = {
    "Au hasard": "Random window",
    "Comme hier": "Same as yesterday",
    SEMAINE: "Same weekday",
    REGLE: "Same day of month",
    BOOSTING: "Boosting, other utilities",
    LOCAL: "Boosting, local history",
    HORAIRE: "Hourly frequency, 60 days",
    FIXE: "Best cycle, fixed before test",
    KUPREA: "Adaptive (this study)",
    MAXIMUM: "Best possible",
}
FR = {
    BOOSTING: "Boosting, autres distributeurs",
    LOCAL: "Boosting, historique local",
    HORAIRE: "Fréquence par heure, 60 jours",
    FIXE: "Meilleur cycle, figé avant",
    KUPREA: "Adaptative (cette étude)",
    REGLE: "Même jour du mois",
}
TEXTES = {
    "en": {
        "coupure": "During the outage", "reprise": "During restart", "recup": "Lower recovery",
        "sens": {"perte": "Capacity lost, 10.6–22.0%", "fixe": "Fixed costs, 20–50%", "prix": "Copper price, ±20%",
                 "cout": "Cost per tonne, ±20%", "recuperation": "Recovery, ±5 points", "surcout": "Ore on diesel, 0–10%"},
        "rdc": "Published\nDRC losses", "perte": "Capacity lost (%)", "sans": "No backup", "diesel": "Diesel",
        "mixte": "Diesel + solar", "minutes": "Minutes after power returns",
        "debit": "Throughput (% of normal)", "teneur": "Copper grade (%)", "mt": "Million tonnes",
        "seuil": "cut-off", "fantome": "Ghost copper (% of profitable)",
        "heures": "Outage hours covered per day", "mine": "Mine",
    },
    "fr": {
        "coupure": "Pendant la coupure", "reprise": "Au redémarrage", "recup": "Récupération réduite",
        "sens": {"perte": "Capacité perdue, 10,6–22,0 %", "fixe": "Coûts fixes, 20–50 %", "prix": "Prix du cuivre, ±20 %",
                 "cout": "Coût par tonne, ±20 %", "recuperation": "Récupération, ±5 points", "surcout": "Minerai au diesel, 0–10 %"},
        "rdc": "Pertes publiées\nen RDC", "perte": "Capacité perdue (%)", "sans": "Aucun secours", "diesel": "Diesel",
        "mixte": "Diesel + solaire", "minutes": "Minutes après le retour du courant",
        "debit": "Débit (% du normal)", "teneur": "Teneur en cuivre (%)", "mt": "Millions de tonnes",
        "seuil": "seuil", "fantome": "Cuivre fantôme (% du rentable)",
        "heures": "Heures de coupure couvertes par jour", "mine": "Mine",
    },
}  # fmt: skip


def nombre(x, decimales, langue):
    """Nombre au format de la langue, prêt pour LaTeX."""
    texte = f"{x:,.{decimales}f}"
    if langue == "fr":
        texte = texte.replace(",", "\\,").replace(".", "{,}")
    return texte.replace("-", "$-$")


def style():
    plt.rcParams.update({
        "font.family": "Liberation Sans", "font.size": 7.5, "axes.spines.top": False,
        "axes.spines.right": False, "axes.edgecolor": "#888888", "axes.linewidth": 0.6,
        "axes.axisbelow": True, "axes.grid": True, "grid.color": "#e8e8e8", "grid.linewidth": 0.5,
        "xtick.major.width": 0.6, "ytick.major.width": 0.6, "pdf.fonttype": 42,
        "axes.titlelocation": "left", "axes.titlesize": 8.5, "axes.titleweight": "bold",
    })  # fmt: skip


def axe(ax, langue):
    """Virgule décimale en français."""
    if langue == "fr":
        for a in (ax.xaxis, ax.yaxis):
            a.set_major_formatter(lambda v, _: f"{v:g}".replace(".", ",").replace("-", "−"))


def fin(fig, nom, langue):
    fig.savefig(DOSSIER / "figures" / f"{nom}_{langue}.pdf", bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)


def figure_simulation(s, langue):
    t = TEXTES[langue]
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.0, 2.5), gridspec_kw={"wspace": 0.28})
    mines = [x["mine"].replace("MINE_", f"{t['mine']} ") for x in s["capacite_perdue"]]
    bas = np.zeros(len(mines))
    for cle, nom, c in (
        ("pendant la coupure", "coupure", BLEU),
        ("au redémarrage", "reprise", ORANGE),
        ("cuivre mal récupéré", "recup", VERT),
    ):
        v = np.array([x[cle] for x in s["capacite_perdue"]])
        a.bar(mines, v, bottom=bas, width=0.5, color=c, edgecolor="white", lw=0.8, label=t[nom])
        bas += v
    for i, v in enumerate(bas):
        a.text(i, v + 0.4, f"{v:.1f}".replace(".", "," if langue == "fr" else "."), ha="center")
    a.set(title="a", ylabel=t["perte"], ylim=(0, 24))
    a.grid(axis="x", visible=False)
    a.legend(frameon=False, loc="upper left", handlelength=1)
    for (cle, d), nom, c in zip(
        s["redemarrage"].items(), ("sans", "diesel", "mixte"), (BLEU, ORANGE, VERT), strict=True
    ):
        assert (cle == "aucun secours") == (nom == "sans")
        b.fill_between(d["minutes"], d["debit_bas"], d["debit_haut"], color=c, alpha=0.2, lw=0)
        b.plot(d["minutes"], d["debit"], color=c, lw=1.5, label=t[nom])
    b.set(title="b", xlabel=t["minutes"], ylabel=t["debit"], ylim=(0, 108), xlim=(0, 120))
    b.legend(frameon=False, loc="lower right", handlelength=1.4)
    fin(fig, "simulation", langue)


def figure_gisement(r, langue):
    t, kd = TEXTES[langue], r["kd"]
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.0, 2.5), gridspec_kw={"wspace": 0.28})
    a.bar(
        np.array(kd["histogramme"]["debut"]) + 0.025,
        kd["histogramme"]["mt"],
        width=0.045,
        color=BLEU,
    )
    a.set(title="a", xlabel=t["teneur"], ylabel=t["mt"], xlim=(0, 1.9))
    pertes = [c for c in kd["fantome"][0] if c != "seuil stable"]
    styles = zip(kd["fantome"][1:], ("#9fc5f3", "#5c9fe8", "#257de0", "#134b8c"), strict=True)
    x = [float(p.strip("%")) for p in pertes]
    for ligne, c in styles:
        y = [ligne[p] for p in pertes]
        b.plot(x, y, color=c, lw=1.5, marker="o", ms=3)
        nom = ligne["seuil stable"].replace(" %", " %" if langue == "fr" else "%")
        nom = nom if langue == "fr" else nom.replace(",", ".")
        b.annotate(
            f"{t['seuil']} {nom}",
            (x[-1], y[-1]),
            xytext=(4, 0),
            textcoords="offset points",
            va="center",
        )
    publiees = [s["capacité perdue (%)"] for s in kd["scenario_rdc"]]
    b.axvspan(min(publiees), max(publiees), color=ENCRE, alpha=0.1, lw=0)
    b.text((min(publiees) + max(publiees)) / 2, 37.3, t["rdc"], va="top", ha="center", fontsize=6.5)
    b.set(title="b", xlabel=t["perte"], ylabel=t["fantome"], xlim=(4, 51), ylim=(-0.5, 38))
    b.set_xticks([10, 20, 30, 40])
    axe(a, langue)
    fin(fig, "gisement", langue)


def figure_sensibilite(r, langue):
    t, s = TEXTES[langue], r["kd"]["sensibilite"]
    fig, ax = plt.subplots(figsize=(3.4, 1.9))
    y = [t["sens"][x["cle"]] for x in s["lignes"]]
    ax.barh(
        y,
        [x["ecart"] for x in s["lignes"]],
        left=[x["bas"] for x in s["lignes"]],
        height=0.55,
        color=BLEU,
    )
    for i, x in enumerate(s["lignes"]):
        ax.text(
            x["haut"] + 0.4,
            i,
            nombre(x["haut"], 1, "en").replace(".", "," if langue == "fr" else "."),
            va="center",
            fontsize=6.5,
        )
        ax.text(
            x["bas"] - 0.4,
            i,
            nombre(x["bas"], 1, "en").replace(".", "," if langue == "fr" else "."),
            va="center",
            ha="right",
            fontsize=6.5,
        )
    ax.axvline(s["central"], color=ENCRE, lw=0.9)
    ax.set(xlabel=t["fantome"], xlim=(-1.5, 30))
    ax.grid(axis="y", visible=False)
    fin(fig, "sensibilite", langue)


def figure_prevision(r, langue):
    t, p = TEXTES[langue], r["prevision"]
    noms = EN if langue == "en" else FR
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.0, 2.9), gridspec_kw={"wspace": 0.62})
    m = sorted(p["moyennes"].items(), key=lambda x: x[1])
    ic = np.array([p["intervalles"][k] for k, _ in m])
    v = np.array([x for _, x in m])
    a.barh([noms.get(k, k) for k, _ in m], v, height=0.6, ecolor="#555555",
           color=[BLEU if k == KUPREA else GRIS for k, _ in m], xerr=[v - ic[:, 0], ic[:, 1] - v],
           error_kw={"lw": 0.8, "capsize": 2})  # fmt: skip
    for i, x in enumerate(v):
        a.text(
            ic[i, 1] + 0.03, i, f"{x:.2f}".replace(".", "," if langue == "fr" else "."), va="center"
        )
    a.set(title="a", xlabel=t["heures"], xlim=(0, 1.75))
    a.grid(axis="y", visible=False)
    d = sorted(p["par_distributeur"], key=lambda x: x[KUPREA] / x[MAXIMUM])
    for i, x in enumerate(d):
        b.plot([0, x[MAXIMUM]], [i, i], color="#e0e0e0", lw=1, zorder=1)
        for k, c, marque in (
            (REGLE, ORANGE, "s"),
            (SEMAINE, VERT, "^"),
            (KUPREA, BLEU, "o"),
            (MAXIMUM, ENCRE, "|"),
        ):
            b.scatter(x[k], i, marker=marque, s=75 if k == KUPREA else 20, zorder=2 if k == KUPREA else 3,
                      label=noms.get(k, k) if i == 0 else None, lw=1.4 if marque in "|o" else 0,
                      **({"facecolors": "white", "edgecolors": c} if k == KUPREA else {"color": c}))  # fmt: skip
    b.set_yticks(
        range(len(d)), [f"{x['distributeur'].split(' (')[0]} ({x['calendriers']})" for x in d]
    )
    b.set(title="b", xlabel=t["heures"], xlim=(0, 1.7))
    b.grid(axis="y", visible=False)
    b.legend(
        frameon=False,
        ncols=2,
        loc="upper center",
        bbox_to_anchor=(0.3, -0.2),
        handletextpad=0.2,
        columnspacing=1,
    )
    for ax in (a, b):
        axe_x = ax.xaxis
        if langue == "fr":
            axe_x.set_major_formatter(lambda v, _: f"{v:g}".replace(".", ","))
    fin(fig, "prevision", langue)


def chiffres(s, r, langue):
    """Commandes LaTeX : chaque chiffre de l'article vient des résultats."""
    n = lambda x, d=2: nombre(x, d, langue)
    p, kd, dl, ref = r["prevision"], r["kd"], r["delestage"], s["reference"]
    moy, ic = p["moyennes"], p["intervalles"]
    perte = {x["mine"][-1]: x for x in s["capacite_perdue"]}
    energie = s["energie"]
    marge = sum(x["marge maintenue avant surcoût (M$)"] for x in energie)
    surcout = sum(x["surcoût d'énergie (M$)"] for x in energie)
    diesel = s["seuils_diesel"][-1]
    fantome = {x["coûts fixes"]: x for x in s["minerai_fantome"]}
    sc = {(x["perte publiée"], x["coûts fixes"]): x for x in kd["scenario_rdc"]}
    moyen = [x for x in kd["scenario_rdc"] if x["coûts fixes"] == "35%"]
    basse, haute = (f(moyen, key=lambda x: x["capacité perdue (%)"]) for f in (min, max))
    six = [x["seuil 0,6 %"] for x in kd["scenario_rdc"]]
    bascule = {x["gisement"]: x["35%"] for x in s["points_bascule"]}
    ctrl = {x["methode"]: x for x in p["controles"]}
    val = {x["methode"]: x for x in p["valeur"]}
    redem = {k: x["au redémarrage"] + x["cuivre mal récupéré"] for k, x in perte.items()}
    # Lien entre les deux parties : les heures gagnées réduisent la capacité perdue
    heures = val[KUPREA]["heures sauvées par an"] - val[REGLE]["heures sauvées par an"]
    hausse_apres = [
        35 * (1 / (1 - x["capacité perdue (%)"] / 100 + heures / 8760) - 1) for x in (basse, haute)
    ]
    lane = {(x["équilibre (%)"], x["actualisation"]): x for x in kd["lane"]}
    ecarts = {x["comparaison"]: x for x in p["ecarts"]}
    apres, sens = p["apres_2024"], kd["sensibilite"]
    autre, quatre = "janvier à septembre 2023, 2 h", "test, 4 h"
    c = {
        "LignesTotal": n(sum(s["lignes"].values()) / 1e6, 1),
        "PerteA": n(perte["A"]["total"], 1), "PerteB": n(perte["B"]["total"], 1), "PerteC": n(perte["C"]["total"], 1),
        "RedemMin": n(min(redem.values()), 1), "RedemMax": n(max(redem.values()), 1),
        "Marge": n(marge, 0), "Surcout": n(surcout, 0), "Retard": n(s["marge_retardee_musd"], 0),
        "SeuilReseau": n(diesel["seuil sur réseau (% Cu)"]), "SeuilDiesel": n(diesel["seuil au diesel (% Cu)"]),
        "HausseDiesel": n(diesel["hausse (%)"], 0), "KwhTonne": n(ref["kwh_par_tonne"], 0),
        "FantomeSimPart": n(fantome["35%"]["part du cuivre rentable (%)"]),
        "FantomeSimTonnes": n(round(fantome["35%"]["cuivre fantôme (t)"], -2), 0),
        "BasculeDisperse": n(bascule["Très dispersé"], 0), "BasculeMoyen": n(bascule["Moyen"], 0),
        "BasculeHomogene": n(bascule["Homogène"], 0),
        "KdBlocs": n(kd["blocs"], 0), "KdCuivre": n(kd["blocs_cuivre"], 0), "KdTeneur": n(kd["teneur_moyenne"]),
        "PerteKamoa": n(sc["Kamoa-Kakula 2024", "35%"]["capacité perdue (%)"], 1),
        "PerteKccDouze": n(sc["KCC 2012", "35%"]["capacité perdue (%)"], 1),
        "PerteKccTreize": n(sc["KCC 2013", "35%"]["capacité perdue (%)"], 1),
        "PerteKccQuatorze": n(sc["KCC 2014", "35%"]["capacité perdue (%)"], 1),
        "PerteKinsevere": n(sc["Kinsevere 2025", "35%"]["capacité perdue (%)"], 1),
        "PerteMin": n(basse["capacité perdue (%)"], 1), "PerteMax": n(haute["capacité perdue (%)"], 1),
        "HausseMin": n(basse["hausse du seuil (%)"], 1), "HausseMax": n(haute["hausse du seuil (%)"], 1),
        "QuatreMin": n(basse["seuil 0,4 %"], 1), "QuatreMax": n(haute["seuil 0,4 %"], 1),
        "SixMin": n(basse["seuil 0,6 %"], 1), "SixMax": n(haute["seuil 0,6 %"], 1),
        "SeptMin": n(basse["seuil 0,7 %"], 1), "SeptMax": n(haute["seuil 0,7 %"], 1),
        "SixFixeMin": n(min(six), 1), "SixFixeMax": n(max(six), 1),
        "Zones": n(dl["zones"], 0), "Calendriers": n(dl["calendriers"], 0), "Distributeurs": n(dl["distributeurs"], 0),
        "Jours": n(dl["jours"], 0), "JoursExamen": n(dl["jours_examen"], 0), "HeuresJour": n(dl["heures_par_jour"], 1),
        "Kuprea": n(moy[KUPREA]), "KupreaBas": n(ic[KUPREA][0]), "KupreaHaut": n(ic[KUPREA][1]),
        "Regle": n(moy[REGLE]), "Boosting": n(moy[BOOSTING]), "Maxi": n(moy[MAXIMUM]), "Hasard": n(moy["Au hasard"]),
        "PartMax": n(100 * moy[KUPREA] / moy[MAXIMUM], 0),
        "Horaire": n(moy[HORAIRE]), "Fixe": n(moy[FIXE]), "Local": n(moy[LOCAL]), "AutreFixe": n(ctrl[FIXE][autre]),
        "GainLocal": n(ecarts[LOCAL]["gain"]), "GainLocalBas": n(ecarts[LOCAL]["bas"]), "GainLocalHaut": n(ecarts[LOCAL]["haut"]),
        "GainFixe": n(ecarts[FIXE]["gain"]),
        "ApresJours": n(apres["jours"], 0), "ApresKuprea": n(apres["moyennes"][KUPREA]),
        "ApresRegle": n(apres["moyennes"][REGLE]), "ApresMaxi": n(apres["moyennes"][MAXIMUM]),
        "LaneMin": n(lane[0.6, "8%"]["fantôme, perte min"], 1), "LaneMax": n(lane[0.6, "8%"]["fantôme, perte max"], 1),
        "SensCentral": n(sens["central"], 1), "SensMin": n(min(x["bas"] for x in sens["lignes"]), 1),
        "SensMax": n(max(x["haut"] for x in sens["lignes"]), 1),
        "Gain": n(p["gain"]), "GainBas": n(p["gain_ic"][0]), "GainHaut": n(p["gain_ic"][1]),
        "AutreKuprea": n(ctrl[KUPREA][autre]), "AutreRegle": n(ctrl[REGLE][autre]), "AutreMaxi": n(ctrl[MAXIMUM][autre]),
        "QuatreKuprea": n(ctrl[KUPREA][quatre]), "QuatreRegle": n(ctrl[REGLE][quatre]), "QuatreMaxi": n(ctrl[MAXIMUM][quatre]),
        "HeuresGagnees": n(heures, 0), "PointsGagnes": n(100 * heures / 8760, 1),
        "HausseApresMin": n(hausse_apres[0], 1), "HausseApresMax": n(hausse_apres[1], 1), "TroisMois": n(p["historique"]["3"]),
        "CuivreGagne": n(round(val[KUPREA]["cuivre contenu (t/an)"] - val[REGLE]["cuivre contenu (t/an)"], -2), 0),
    }  # fmt: skip
    lignes = [f"\\newcommand{{\\r{cle}}}{{{v}}}" for cle, v in c.items()]
    corps = []
    for x in moyen:
        cellules = [
            x["perte publiée"],
            n(x["capacité perdue (%)"], 1),
            n(x["hausse du seuil (%)"], 1),
        ]
        corps.append(
            " & ".join(cellules + [n(x[f"seuil {t} %"]) for t in ("0,4", "0,5", "0,6", "0,7")])
            + r" \\"
        )
    lignes.append("\\newcommand{\\rTableScenario}{%\n" + "\n".join(corps) + "}")
    (DOSSIER / f"chiffres_{langue}.tex").write_text("\n".join(lignes) + "\n", encoding="utf-8")


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--pdf", action="store_true")
    o = a.parse_args()
    (DOSSIER / "figures").mkdir(parents=True, exist_ok=True)
    s, r = charger("simulation"), charger("reel")
    style()
    for langue in ("en", "fr"):
        figure_simulation(s, langue)
        figure_gisement(r, langue)
        figure_prevision(r, langue)
        figure_sensibilite(r, langue)
        chiffres(s, r, langue)
        if o.pdf:
            commande = ["latexmk", "-pdf", "-interaction=nonstopmode", "-halt-on-error", "-quiet"]
            subprocess.run([*commande, f"kuprea_{langue}.tex"], cwd=DOSSIER, check=True)


if __name__ == "__main__":
    main()
