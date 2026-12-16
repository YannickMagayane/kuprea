import numpy as np
import pandas as pd
import pytest
import tableau_de_bord

import resultats
from article import nombre


def test_aller_retour(tmp_path, monkeypatch):
    monkeypatch.setattr(resultats, "DOSSIER", tmp_path / "r")
    contenu = {
        "t": pd.DataFrame({"a": [1, np.nan]}),
        "v": np.float64(0.1) + 0.2,
        "d": pd.Timestamp("2024-01-02"),
    }
    resultats.enregistrer("essai", contenu)
    assert resultats.charger("essai") == {
        "t": [{"a": 1.0}, {"a": None}],
        "v": 0.3,
        "d": "2024-01-02",
    }


def test_resultat_absent(tmp_path, monkeypatch):
    monkeypatch.setattr(resultats, "DOSSIER", tmp_path)
    with pytest.raises(FileNotFoundError, match="exécutez d'abord"):
        resultats.charger("absent")


def test_le_tableau_de_bord_est_autonome(monkeypatch):
    """Données et bibliothèque incluses ; un texte ne peut pas fermer la balise script."""
    monkeypatch.setattr(tableau_de_bord, "charger", lambda nom: {"nom": "</script><b>"})
    html = tableau_de_bord.page()
    assert "/*DONNEES*/" not in html and "/*PLOTLY*/" not in html
    assert "</script><b>" not in html
    assert "<script src=" not in html


def test_nombres_de_l_article():
    assert nombre(1234.5, 1, "en") == "1,234.5"
    assert nombre(1234.5, 1, "fr") == "1\\,234{,}5"
