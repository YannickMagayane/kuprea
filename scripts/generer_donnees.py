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
