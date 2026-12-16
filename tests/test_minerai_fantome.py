import numpy as np
import pytest
from minerai_fantome import seuil_pct


def test_seuil_sans_coupure_est_le_seuil_classique():
    assert seuil_pct(50, 10_000, 0.8) == pytest.approx(0.625)
    assert seuil_pct(50, 10_000, 0.8, 1.0, 0.5) == pytest.approx(0.625)


def test_moins_de_courant_augmente_le_seuil():
    assert seuil_pct(50, 10_000, 0.8, 0.5, 0.4) == pytest.approx(0.625 * 1.4)


def test_sans_cout_fixe_la_disponibilite_ne_change_rien():
    assert seuil_pct(50, 10_000, 0.8, 0.5, 0.0) == pytest.approx(0.625)


@pytest.mark.parametrize("dispo", [0, -0.1, 1.1])
def test_disponibilite_invalide(dispo):
    with pytest.raises(ValueError):
        seuil_pct(50, 10_000, 0.8, dispo, 0.5)


def test_part_fixe_invalide():
    with pytest.raises(ValueError):
        seuil_pct(50, 10_000, 0.8, 0.9, 1.5)
