import numpy as np
import pandas as pd
import pytest
from analyser_mine import FichierInvalide, analyser, lire, main, verifier
from classeur_excel import PARAMETRES, ecrire_modele

P = {cle: valeur for cle, valeur, *_ in PARAMETRES}


def mine(jours=365, perte=900.0, graine=0):
    """Mine dont on connaît la perte exacte par heure sans réseau."""
    rng = np.random.default_rng(graine)
    heures = np.where(rng.random(jours) < 0.5, rng.uniform(0.5, 8, jours), 0)
    tonnes = 22_000 - perte * heures + rng.normal(0, 600, jours)
    return pd.DataFrame(
        {
            "date": pd.date_range("2025-01-01", periods=jours),
            "mine": "TEST",
            "minerai_traite_t": tonnes,
            "teneur_entree_cu_pct": 2.0,
            "cuivre_produit_t": tonnes * 0.02 * 0.85,
            "heures_sans_reseau": heures,
            "energie_diesel_kwh": heures * 5000,
        }
    )


def test_retrouve_la_perte_connue():
    r = analyser(verifier(mine(), P), P).iloc[0]
    assert r.tonnes_perdues_par_heure == pytest.approx(900, rel=0.05)
    assert r.minimum_95 < 900 < r.maximum_95
    assert r.seuil_avec_coupures_pct > r.seuil_courant_stable_pct


def test_ne_trouve_pas_de_perte_quand_il_n_y_en_a_pas():
    r = analyser(verifier(mine(perte=0), P), P).iloc[0]
    assert "Aucune perte" in r.conclusion


def test_refuse_de_conclure_avec_trop_peu_de_jours():
    assert "insuffisantes" in analyser(verifier(mine(jours=20), P), P).iloc[0].conclusion


@pytest.mark.parametrize(
    ("colonne", "valeur", "message"),
    [
        ("heures_sans_reseau", 30, "au-dessus de 24"),
        ("minerai_traite_t", -5, "négative"),
        ("cuivre_produit_t", 1e6, "plus de cuivre"),
        ("date", "n'importe quoi", "illisible"),
        ("teneur_entree_cu_pct", "abc", "non numérique"),
    ],
)
def test_signale_la_ligne_fautive(colonne, valeur, message):
    d = mine(70).astype({colonne: object})
    d.loc[3, colonne] = valeur
    with pytest.raises(FichierInvalide, match=message) as e:
        verifier(d, P)
    assert "exemple 5" in str(e.value)


def test_colonne_absente_et_doublon():
    with pytest.raises(FichierInvalide, match="Colonnes absentes : mine"):
        verifier(mine(70).drop(columns="mine"), P)
    with pytest.raises(FichierInvalide, match="double"):
        verifier(pd.concat([mine(70), mine(1)]), P)


def test_modele_lisible_et_rapport_cree(tmp_path, capsys):
    ecrire_modele(tmp_path)
    modele = tmp_path / "modele_import" / "modele_kuprea.xlsx"
    _, p, fournis = lire(modele)
    assert fournis and p == pytest.approx(P)
    csv = tmp_path / "ma_mine.csv"
    mine().to_csv(csv, index=False)
    assert main([str(csv)]) == 0
    assert (tmp_path / "rapport_ma_mine.xlsx").exists()
    assert main([str(tmp_path / "absent.csv")]) == 1
    assert "introuvable" in capsys.readouterr().err
