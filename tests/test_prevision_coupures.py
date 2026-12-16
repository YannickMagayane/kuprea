import numpy as np
import pandas as pd
import pytest
from prevision_coupures import fenetres, meilleure_fenetre, serie_horaire, variables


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
