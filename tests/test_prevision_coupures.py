import numpy as np
import pandas as pd
import pytest
from prevision_coupures import (
    DEBUT_REGLES,
    appliquer_choix,
    choix_adaptatif,
    choix_fixe,
    fenetres,
    gains_des_regles,
    intervalle_groupe,
    meilleure_fenetre,
    score_horaire,
    serie_horaire,
    variables,
)


def test_les_coupures_qui_se_chevauchent_comptent_une_fois():
    c = pd.DataFrame(
        {
            "area_name": ["a", "a"],
            "start": pd.to_datetime(["2023-01-01 10:00", "2023-01-01 12:00"]),
            "end": pd.to_datetime(["2023-01-01 12:30", "2023-01-01 14:30"]),
        }
    )
    _, h = serie_horaire(c, "2023-01-01", "2023-01-02")
    assert h.sum() == pytest.approx(4.5)
    assert h[0, 0, 14] == pytest.approx(0.5)


def test_aucune_information_future():
    """Changer tout ce qui suit la décision (veille à 18 h) ne change pas les variables."""
    rng = np.random.default_rng(0)
    h = rng.random((3, 60, 24)).astype("float32")
    dates = pd.date_range("2023-01-01", periods=60)
    avant = variables(h, 50, dates)
    h[:, 49, 18:] = 9
    h[:, 50:] = 9
    np.testing.assert_array_equal(avant, variables(h, 50, dates))


def test_historique_insuffisant():
    with pytest.raises(ValueError, match="historique"):
        variables(np.zeros((1, 60, 24), "float32"), 5, pd.date_range("2023-01-01", periods=60))


def test_meilleure_fenetre():
    score = np.zeros((1, 24))
    score[0, 10:12] = 1
    assert meilleure_fenetre(score, 2).tolist() == [10]
    assert fenetres(score, 2)[0, 10] == 2


def test_la_methode_adaptative_trouve_un_cycle_inconnu():
    """Une zone coupée à une heure différente selon un cycle de 9 jours."""
    h = np.zeros((1, 260, 24), "float32")
    for j in range(260):
        debut = 2 * (j % 9)
        h[0, j, debut : debut + 2] = 1
    dates = pd.date_range("2023-01-01", periods=260)
    gains = gains_des_regles(h, dates, 2)
    obtenu = appliquer_choix(gains, choix_adaptatif(gains))
    assert obtenu[0, 60:].mean() == pytest.approx(2)


def test_le_choix_ignore_la_veille_et_la_suite():
    rng = np.random.default_rng(0)
    gains = rng.random((4, 3, 100))
    avant = choix_adaptatif(gains)[:, 50]
    gains[:, :, 49:] = rng.random((4, 3, 51)) * 100
    np.testing.assert_array_equal(avant, choix_adaptatif(gains)[:, 50])


def test_les_regles_n_utilisent_pas_le_futur():
    rng = np.random.default_rng(0)
    h = rng.random((2, 120, 24)).astype("float32")
    dates = pd.date_range("2023-01-01", periods=120)
    a = DEBUT_REGLES + 20
    debut = gains_des_regles(h, dates, 2)[:, :, : a - DEBUT_REGLES]
    h[:, a:] = 9
    np.testing.assert_array_equal(debut, gains_des_regles(h, dates, 2)[:, :, : a - DEBUT_REGLES])


def test_choix_fixe_ignore_la_veille_et_la_suite():
    gains = np.zeros((2, 1, 10))
    gains[0, 0, :4] = 1  # la règle 0 gagne avant le test
    gains[1, 0, 4:] = 9  # la règle 1 gagne ensuite, y compris la veille (indice 4)
    assert (choix_fixe(gains, 5) == 0).all()


def test_score_horaire_ignore_la_veille():
    h = np.zeros((1, 10, 24))
    h[0, 9] = 1
    assert score_horaire(h, 10).sum() == 0
    assert score_horaire(h, 11, 5)[0, 0] == pytest.approx(0.2)


def test_l_intervalle_groupe_tient_compte_des_zones_liees():
    """Des zones identiques dans un groupe n'apportent pas d'information en plus."""
    x = np.repeat(np.array([[0.0], [1.0]]), 50, axis=0) * np.ones((1, 14))
    bas, haut = intervalle_groupe(x, np.repeat(["a", "b"], 50), np.repeat([1, 2], 7))
    assert bas == 0 and haut == 1
