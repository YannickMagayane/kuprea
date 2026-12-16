"""Construit le tableau de bord interactif à partir des résultats des notebooks 01 et 02.

Usage : uv run scripts/tableau_de_bord.py   (écrit notebooks/tableau_de_bord.html)
Le fichier est autonome : il s'ouvre dans un navigateur, sans serveur ni Internet.
"""

import json
from pathlib import Path

from plotly.offline import get_plotlyjs

from resultats import charger

RACINE = Path(__file__).parents[1]
MODELE = Path(__file__).with_name("tableau_de_bord.modele.html")
SORTIE = RACINE / "notebooks" / "tableau_de_bord.html"


def page():
    donnees = {"simulation": charger("simulation"), "reel": charger("reel")}
    texte = json.dumps(donnees, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = MODELE.read_text(encoding="utf-8")
    return html.replace("/*DONNEES*/null", texte).replace("/*PLOTLY*/", get_plotlyjs())


def ecrire(chemin=SORTIE):
    chemin.write_text(page(), encoding="utf-8")
    return chemin


if __name__ == "__main__":
    print(ecrire())
