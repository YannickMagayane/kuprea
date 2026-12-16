import numpy as np
import pytest
from minerai_fantome import metal_au_dessus, part_fantome, politique_lane, seuil_pct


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


def test_formule_du_metal_egale_la_simulation():
    rng = np.random.default_rng(0)
    g = 2.0 * rng.lognormal(-(0.6**2) / 2, 0.6, 1_000_000)
    assert metal_au_dessus(1.0, 2.0, 0.6) == pytest.approx(g[g >= 1].sum() / g.sum(), abs=0.003)


def test_part_fantome_nulle_si_le_seuil_ne_bouge_pas():
    assert part_fantome(0.7, 0.7, 2.0, 0.5) == pytest.approx(0)
    assert 0 < part_fantome(0.7, 0.9, 2.0, 0.5) < 1


def test_le_diesel_augmente_le_seuil():
    assert seuil_pct(50, 10_000, 0.8, surcout=10) == pytest.approx(0.75)


def test_lane_sans_actualisation_redonne_la_teneur_d_equilibre():
    teneurs, tonnes = np.linspace(0.2, 2, 500), np.full(500, 1e5)
    r = politique_lane(teneurs, tonnes, 0.5, 1e7, 0.4, taux=0, disponibilite=0.8)
    attendu = 0.5 * (0.6 + 0.4 / 0.8)
    assert r["seuil_debut"] == pytest.approx(attendu, abs=0.005)
    assert r["seuil_fin"] == pytest.approx(attendu, abs=0.005)


def test_lane_le_cout_d_opportunite_rend_le_debut_de_mine_plus_selectif():
    teneurs, tonnes = np.linspace(0.2, 2, 500), np.full(500, 1e5)
    r = politique_lane(teneurs, tonnes, 0.5, 1e7, 0.4, taux=0.08)
    assert r["seuil_debut"] > r["seuil_fin"] + 0.02
    assert r["seuil_fin"] == pytest.approx(0.5, abs=0.005)
