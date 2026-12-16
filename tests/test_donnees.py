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


def test_minutes_depuis_retour():
    pas = 1440 / generer_donnees.PAR_JOUR
    coupe = np.array([[False, True, True, False, False]])
    assert minutes_depuis_retour(coupe).tolist() == [[np.inf, 0, 0, pas, 2 * pas]]


def test_les_coupures_reduisent_la_production(jeu):
    _, con, _, _ = jeu
    for mine in MINES:
        sans, avec = con.execute(f"""
            SELECT avg(cuivre_produit_t) FILTER (heures_sans_courant = 0),
                   avg(cuivre_produit_t) FILTER (heures_sans_courant >= 4)
            FROM production_jour WHERE mine = '{mine}'""").fetchone()
        assert avec < 0.96 * sans


def test_liens_et_unicite(jeu):
    _, con, _, _ = jeu
    assert un(con, "SELECT count(*) FROM carottes ANTI JOIN forages USING (forage_id)") == 0
    assert un(con, "SELECT count(*) FROM forages ANTI JOIN zones USING (zone_id)") == 0
    assert un(con, "SELECT count(*) - count(DISTINCT zone_id) FROM decisions") == 0
    assert un(con, "SELECT count(*) - count(DISTINCT forage_id) FROM forages") == 0


def test_pendant_une_coupure_seul_le_secours_tourne(jeu):
    _, con, _, _ = jeu
    sans_secours = "coupure_courant AND mine = 'MINE_C' AND year(horodatage) < 2022"
    assert un(con, f"SELECT sum(alimentation_t) FROM usine_minute WHERE {sans_secours}") == 0
    reseau = "abs(energie_kwh - energie_diesel_kwh - energie_solaire_kwh)"
    assert un(con, f"SELECT max({reseau}) FROM usine_minute WHERE coupure_courant") < 0.2
    assert (
        un(con, "SELECT max(energie_diesel_kwh) FROM usine_minute WHERE NOT coupure_courant") == 0
    )
    assert un(con, "SELECT sum(energie_diesel_kwh) FROM usine_minute WHERE mine = 'MINE_A'") > 0


def test_solaire_seulement_le_jour_et_apres_installation(jeu):
    _, con, _, _ = jeu
    debut, matin, soir = con.execute("""
        SELECT min(year(horodatage)), min(hour(horodatage)), max(hour(horodatage))
        FROM usine_minute WHERE energie_solaire_kwh > 0""").fetchone()
    assert debut == 2020
    assert (matin, soir) >= (6, 17) and soir < 18


def test_redemarrage_part_du_niveau_secouru():
    coupe = np.array([[False, True, False, False]])
    marche, perturbe = regime_usine(coupe, np.full((1, 4), 0.4))
    assert marche[0, 0] == 1 and marche[0, 1] == 0.4
    assert 0.4 < marche[0, 2] < marche[0, 3] <= 1
    assert perturbe[0, 1] == 0 and 0 < perturbe[0, 2] < 0.6


def test_causes_coherentes(jeu):
    _, _, _, verite = jeu
    assert verite.faux_sterile.any()
    assert ((verite.cause == "aucune") == ~verite.faux_sterile).all()
    assert verite.loc[verite.faux_sterile, "annee_abandon"].notna().all()


def test_meme_graine_meme_resultat(jeu, tmp_path):
    _, _, comptes, verite = jeu
    comptes2, verite2 = generer(tmp_path, graine=7, echelle=0.05)
    assert comptes2 == comptes
    pd.testing.assert_frame_equal(verite, verite2)


def test_modele_import_excel_et_csv_identiques(jeu):
    sortie, _, _, _ = jeu
    d = sortie / "modele_import"
    excel = pd.read_excel(d / "modele_kuprea.xlsx", sheet_name="donnees")
    csv = pd.read_csv(d / "modele_kuprea.csv", parse_dates=["date"])
    pd.testing.assert_frame_equal(excel, csv, check_dtype=False)


def test_classeur_complet_et_synthese_exacte(jeu):
    sortie, con, _, _ = jeu
    feuilles = pd.read_excel(sortie / "apercu_kuprea.xlsx", sheet_name=None, header=None)
    assert {"Accueil", "Tableau de bord", "Synthèse", "Simulateur"} <= set(feuilles)
    cuivre = pd.to_numeric(feuilles["Synthèse"].iloc[4:, 4]).sum()
    attendu = un(con, "SELECT sum(cuivre_produit_t) FROM production_jour")
    assert cuivre == pytest.approx(attendu, rel=1e-3)
