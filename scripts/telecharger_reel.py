"""Télécharge les données réelles dans donnees/reelles/ (dossier exclu de Git).

- Gisement KD (cuivre, Arizona), MineLib : usage académique, ne pas redistribuer.
- Délestages programmés d'Afrique du Sud, eskom-calendar : CC BY-NC-SA 4.0, usage non commercial.

Usage : uv run scripts/telecharger_reel.py
"""

import urllib.request
from pathlib import Path

DOSSIER = Path(__file__).parents[1] / "donnees" / "reelles"
HF = "https://huggingface.co/datasets/beyarkay/south-africa-loadshedding/resolve/main/data"
SOURCES = {
    "kd/kd.blocks": "https://minelib.org/v1/data/kd.blocks",
    "delestage/outages.parquet": f"{HF}/outages.parquet",
    "delestage/areas.parquet": f"{HF}/areas.parquet",
}


def telecharger():
    for nom, url in SOURCES.items():
        cible = DOSSIER / nom
        if cible.exists():
            print(f"déjà présent : {nom}")
            continue
        cible.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(url, timeout=120) as reponse:
            contenu = reponse.read()
        cible.write_bytes(contenu)
        print(f"téléchargé : {nom} ({len(contenu) / 1e6:.1f} Mo)")


if __name__ == "__main__":
    telecharger()
