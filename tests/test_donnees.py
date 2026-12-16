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


def test_la_verite_reste_hors_de_la_base(jeu):
    _, con, _, _ = jeu
    colonnes = {r[0] for r in con.execute("SELECT column_name FROM duckdb_columns()").fetchall()}
    assert not colonnes & {"faux_sterile", "cu_vrai_pct", "cause", "rentable_aujourdhui"}


def test_periode_et_activite_quotidienne(jeu):
    _, con, _, _ = jeu
    for mine, debut in MINES.items():
        attendu = (FIN - pd.Timestamp(f"{debut}-01-01")).days + 1
        requete = f"SELECT count(*) FROM production_jour WHERE mine = '{mine}'"
        assert un(con, requete) == attendu
    assert pd.Timestamp(un(con, "SELECT max(jour) FROM production_jour")) == FIN
    assert pd.Timestamp(un(con, "SELECT max(date_forage) FROM forages")) <= FIN


def test_bilan_de_masse_avec_pile(jeu):
    """Tout ce qui entre à l'usine est traité ou attend dans une pile de taille limitée."""
    _, con, _, _ = jeu
    mini, maxi = con.execute("""
        SELECT min(pile), max(pile) FROM (
            SELECT sum(coalesce(tonnes_usine, 0) - alimentation_t)
                   OVER (PARTITION BY mine ORDER BY jour) AS pile
            FROM production_jour)""").fetchone()
    assert mini > -1
    assert maxi <= PILE_JOURS * CAPACITE_PAR_TRAJET * TRAJETS_JOUR * 0.05 + 1


def test_pile_pleine_detourne_les_camions():
    tonnes, teneur = np.full(4, 10.0), np.array([1.0, 3.0, 2.0, 2.0])
    accepte, traite, ten, (pile, metal) = alimenter_usine(
        tonnes, teneur, np.zeros(4, int), np.ones(4, bool), np.array([10.0]), 10.0, (0.0, 0.0)
    )
    assert accepte.tolist() == [True, True, False, False]
    assert (traite[0], ten[0], pile, metal) == (10.0, 2.0, 10.0, 20.0)
