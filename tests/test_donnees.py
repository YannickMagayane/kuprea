"""Cohérence des données générées, sur une version réduite (5 %)."""

import duckdb
import generer_donnees
import numpy as np
import pandas as pd
import pytest
from generer_donnees import (
    CAPACITE_PAR_TRAJET,
    FIN,
    MINES,
    PILE_JOURS,
    TRAJETS_JOUR,
    alimenter_usine,
    exploitation_annee,
    generer,
    meilleur_composite,
    minutes_depuis_retour,
    regime_usine,
)


@pytest.fixture(scope="module", autouse=True)
def usine_allegee():
    """Une mesure toutes les 10 minutes suffit aux tests."""
    with pytest.MonkeyPatch.context() as m:
        m.setattr(generer_donnees, "PAR_JOUR", 144)
        yield


@pytest.fixture(scope="module")
def jeu(tmp_path_factory):
    sortie = tmp_path_factory.mktemp("donnees")
    comptes, verite = generer(sortie, graine=7, echelle=0.05)
    with duckdb.connect(str(sortie / "kuprea.duckdb"), read_only=True) as con:
        yield sortie, con, comptes, verite


def un(con, sql):
    return con.execute(sql).fetchone()[0]


def test_meilleur_composite_ne_melange_pas_les_trous():
    teneur = np.array([0, 0, 4, 4, 4, 4, 0, 0.0])
    trou = np.array([0, 0, 0, 0, 1, 1, 1, 1])
    assert meilleur_composite(teneur, trou, 2).tolist() == [2.0, 2.0]


def test_un_camion_ne_fait_pas_deux_trajets_a_la_fois():
    rng = np.random.default_rng(1)
    c = exploitation_annee(rng, "MINE_A", 0, 2008, 2026, 0.6, 400)[0]["camions"]
    c = c.sort_values(["camion_id", "horodatage"])
    fin = c.horodatage + pd.to_timedelta(c.duree_min, unit="min")
    suivant = c.groupby("camion_id").horodatage.shift(-1)
    assert (fin > suivant).mean() < 0.0005
