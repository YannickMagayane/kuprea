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
