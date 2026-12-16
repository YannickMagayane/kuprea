"""Échange de résultats entre les notebooks, le tableau de bord et l'article (dossier resultats/)."""

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

DOSSIER = Path(__file__).parents[1] / "resultats"


def _simple(x):
    """Convertit les objets pandas et numpy en types JSON ; une valeur manquante devient null."""
    if isinstance(x, pd.DataFrame):
        return [_simple(ligne) for ligne in x.to_dict("records")]
    if isinstance(x, dict):
        return {str(cle): _simple(valeur) for cle, valeur in x.items()}
    if isinstance(x, (list, tuple, np.ndarray, pd.Series)):
        return [_simple(valeur) for valeur in x]
    if isinstance(x, pd.Timestamp):
        return x.date().isoformat()
    if isinstance(x, np.generic):
        x = x.item()
    if isinstance(x, float):
        # 10 chiffres significatifs : deux exécutions donnent exactement le même fichier
        return float(f"{x:.10g}") if math.isfinite(x) else None
    return x


def enregistrer(nom, contenu):
    DOSSIER.mkdir(exist_ok=True)
    texte = json.dumps(_simple(contenu), ensure_ascii=False, indent=1, allow_nan=False)
    (DOSSIER / f"{nom}.json").write_text(texte + "\n", encoding="utf-8")


def charger(nom):
    chemin = DOSSIER / f"{nom}.json"
    if not chemin.is_file():
        raise FileNotFoundError(
            f"{chemin.name} est absent : exécutez d'abord les notebooks 01 et 02."
        )
    return json.loads(chemin.read_text(encoding="utf-8"))
