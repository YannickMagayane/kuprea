"""Crée les classeurs Excel de Kuprea à partir de la base DuckDB.

- apercu_kuprea.xlsx : accueil, tableau de bord, synthèse, simulateur de seuil, extraits des tables ;
- modele_import/ : fichier à remplir par une entreprise minière (Excel et CSV).

Usage : uv run scripts/classeur_excel.py [--donnees donnees]
"""

import argparse
from pathlib import Path

import duckdb
import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.drawing.line import LineProperties
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as lettre
from openpyxl.worksheet.datavalidation import DataValidation

NUIT, CUIVRE, SABLE, GRIS, BLANC = "1F2A33", "B8622E", "FAF5F0", "667380", "FFFFFF"
SERIES = ["B8622E", "1F5673", "4C9A8A"]  # cuivre, bleu pétrole, vert
POLICE = "Arial"
LIGNES_EXTRAIT = 1000
TRAIT = Border(bottom=Side(style="thin", color="E3DDD7"))

TABLES = {
    "production_jour": "Résumé par mine et par jour",
    "usine_minute": "Usine minute par minute, avec les sources d'énergie",
    "camions": "Un trajet par ligne",
    "pannes": "Arrêts d'équipements",
    "secours_electrique": "Générateurs et panneaux solaires installés",
    "marche_mensuel": "Prix, coûts et teneur de coupure simulés",
    "zones": "Zones de 200 m : roche, failles, routes, géophysique",
    "echantillons_sol": "Analyses de sol en cuivre et cobalt",
    "forages": "Trous de forage et leur résultat",
    "carottes": "Analyses tous les 1,5 m",
    "decisions": "Découverte ou abandon d'une zone",
    "resume_zone": "Résumé par zone",
}


def fond(couleur):
    return PatternFill("solid", fgColor=couleur)


def ecrire(ws, ref, valeur, taille=10, gras=False, couleur=NUIT, fmt=None, aligne=None):
    c = ws[ref]
    c.value = valeur
    c.font = Font(name=POLICE, size=taille, bold=gras, color=couleur)
    if fmt:
        c.number_format = fmt
    c.alignment = aligne or Alignment(vertical="center")
    return c


def feuille(wb, nom, titre, sous_titre, colonnes, onglet=CUIVRE):
    """Feuille avec bandeau de titre, sans quadrillage, prête à imprimer en paysage."""
    ws = wb.create_sheet(nom)
    ws.sheet_view.showGridLines = False
    ws.sheet_properties.tabColor = onglet
    for ligne in (1, 2):
        for col in range(1, max(colonnes, 8) + 1):
            ws.cell(ligne, col).fill = fond(NUIT)
    ws.row_dimensions[1].height, ws.row_dimensions[2].height = 34, 20
    marge = Alignment(vertical="center", indent=1)
    ecrire(ws, "A1", titre, 18, True, BLANC, aligne=marge)
    ecrire(ws, "A2", sous_titre, 10, False, "E8D5C8", aligne=marge)
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    return ws


def entetes(ws, ligne, noms, debut=1):
    for i, nom in enumerate(noms):
        c = ws.cell(ligne, debut + i, nom)
        c.font = Font(name=POLICE, size=10, bold=True, color=BLANC)
        c.fill = fond(CUIVRE)
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[ligne].height = 32


def format_colonne(nom, serie):
    if pd.api.types.is_datetime64_any_dtype(serie):
        heure = (serie.dropna().dt.normalize() != serie.dropna()).any()
        return "dd/mm/yyyy hh:mm" if heure else "dd/mm/yyyy"
    if pd.api.types.is_bool_dtype(serie) or not pd.api.types.is_numeric_dtype(serie):
        return None
    if nom in ("an", "annee") or nom.startswith("annee_") or nom.endswith("_id"):
        return "0"
    maxi = serie.abs().max()
    if pd.api.types.is_integer_dtype(serie) or maxi >= 1000:
        return "#,##0"
    return "0.000" if maxi < 10 else "#,##0.0"


def tableau(ws, d, ligne=4, noms=None):
    """Tableau stylé avec filtre, lignes alternées et formats adaptés."""
    entetes(ws, ligne, noms or [n.replace("_", " ") for n in d.columns])
    police, pair = Font(name=POLICE, size=10, color=NUIT), fond(SABLE)
    formats = [format_colonne(n, d[n]) for n in d.columns]
    for i, valeurs in enumerate(d.itertuples(index=False), ligne + 1):
        for j, v in enumerate(valeurs, 1):
            if pd.isna(v):
                v = None
            elif isinstance(v, bool):
                v = "oui" if v else "non"
            c = ws.cell(i, j, v)
            c.font, c.border = police, TRAIT
            if formats[j - 1]:
                c.number_format = formats[j - 1]
            if i % 2:
                c.fill = pair
    for j, nom in enumerate(d.columns, 1):
        ws.column_dimensions[lettre(j)].width = min(max(len(nom) * 0.8 + 5, 14), 24)
    fin = ligne + len(d)
    ws.auto_filter.ref = f"A{ligne}:{lettre(len(d.columns))}{fin}"
    ws.freeze_panes = ws.cell(ligne + 1, 1)
    ws.print_title_rows = f"{ligne}:{ligne}"
    return fin


def synthese(con):
    return con.execute("""
        SELECT mine, year(jour) AS annee, count(*) AS jours,
               round(sum(alimentation_t)) AS minerai_traite_t,
               round(sum(cuivre_produit_t)) AS cuivre_produit_t,
               round(sum(heures_sans_courant), 1) AS heures_sans_courant,
               round(sum(energie_kwh - energie_diesel_kwh - energie_solaire_kwh) / 1e3) AS reseau_mwh,
               round(sum(energie_diesel_kwh) / 1e3) AS diesel_mwh,
               round(sum(energie_solaire_kwh) / 1e3) AS solaire_mwh
        FROM production_jour GROUP BY ALL ORDER BY ALL""").df()


def style_graphique(g, titre, unite, ancre, ws, largeur=14.6, hauteur=8.2):
    g.title, g.y_axis.title = titre, unite
    g.width, g.height = largeur, hauteur
    g.roundedCorners = False
    g.title.overlay = g.y_axis.title.overlay = False
    g.legend.position, g.legend.overlay = "b", False
    g.x_axis.delete = g.y_axis.delete = False
    g.y_axis.majorGridlines.spPr = GraphicalProperties(ln=LineProperties(solidFill="E6E6E6"))
    g.x_axis.tickLblSkip = 2
    g.y_axis.number_format = "#,##0"
    g.x_axis.number_format = "0"
    for s, couleur in zip(g.series, SERIES, strict=False):
        if isinstance(g, LineChart):
            s.graphicalProperties.line.solidFill = couleur
            s.graphicalProperties.line.width = 28000
            s.smooth = False
        else:
            s.graphicalProperties.solidFill = couleur
            s.graphicalProperties.line.solidFill = BLANC
    ws.add_chart(g, ancre)


def feuille_series(wb, s, fin):
    """Séries par année, en formules liées à la synthèse : elles alimentent les graphiques."""
    ws = feuille(wb, "Séries", "Séries annuelles", "Calculées depuis la feuille Synthèse", 10, GRIS)
    mines, annees = sorted(s.mine.unique()), range(s.annee.min(), s.annee.max() + 1)
    noms = ["Année", *[f"{m} cuivre (t)" for m in mines], *[f"{m} heures/jour" for m in mines]]
    entetes(ws, 4, [*noms, "Réseau (GWh)", "Diesel (GWh)", "Solaire (GWh)"])
    existe = set(zip(s.mine, s.annee, strict=True))

    def somme(col, i, mine=None):
        filtre = f',Synthèse!$A$5:$A${fin},"{mine}"' if mine else ""
        return f"SUMIFS(Synthèse!${col}$5:${col}${fin},Synthèse!$B$5:$B${fin},$A{i}{filtre})"

    for i, an in enumerate(annees, 5):
        ecrire(ws, f"A{i}", int(an), gras=True, fmt="0")
        for k, mine in enumerate(mines):
            if (mine, an) in existe:
                ecrire(ws, f"{lettre(2 + k)}{i}", "=" + somme("E", i, mine), fmt="#,##0")
                heures = f"={somme('F', i, mine)}/{somme('C', i, mine)}"
                ecrire(ws, f"{lettre(5 + k)}{i}", heures, fmt="0.00")
        for k, col in enumerate("GHI"):
            ecrire(ws, f"{lettre(8 + k)}{i}", f"={somme(col, i)}/1000", fmt="#,##0.0")
        for j in range(1, 11):
            ws.cell(i, j).border = TRAIT
    for j in range(1, 11):
        ws.column_dimensions[lettre(j)].width = 16
    ws.freeze_panes = "B5"
    return ws, mines, 4 + len(annees)


def feuille_tableau_de_bord(wb, ws, series, mines, fin_series, fin):
    annees = Reference(series, min_col=1, min_row=5, max_row=fin_series)
    cartes = [
        ("A", "CUIVRE PRODUIT (t)", f"=SUM(Synthèse!E5:E{fin})", "#,##0"),
        ("D", "MINERAI TRAITÉ (Mt)", f"=SUM(Synthèse!D5:D{fin})/1000000", "#,##0.0"),
        (
            "G",
            "SANS RÉSEAU (h/jour)",
            f"=SUM(Synthèse!F5:F{fin})/SUM(Synthèse!C5:C{fin})",
            "0.00",
        ),
        ("J", "ÉNERGIE DIESEL (GWh)", f"=SUM(Synthèse!H5:H{fin})/1000", "#,##0"),
        ("M", "ÉNERGIE SOLAIRE (GWh)", f"=SUM(Synthèse!I5:I{fin})/1000", "#,##0"),
    ]
    centre = Alignment(horizontal="center", vertical="center")
    for col, nom, formule, fmt in cartes:
        debut = ord(col) - 64
        for ligne in (4, 5):
            for j in range(debut, debut + 2):
                ws.cell(ligne, j).fill = fond(SABLE)
                ws.cell(ligne, j).border = Border(
                    top=Side(style="thick", color=CUIVRE) if ligne == 4 else None
                )
            ws.merge_cells(start_row=ligne, end_row=ligne, start_column=debut, end_column=debut + 1)
        ecrire(ws, f"{col}4", nom, 9, True, GRIS, aligne=centre)
        ecrire(ws, f"{col}5", formule, 20, True, CUIVRE, fmt, centre)
    for j in range(1, 15):
        ws.column_dimensions[lettre(j)].width = 3 if j % 3 == 0 else 14.5
    ws.row_dimensions[4].height, ws.row_dimensions[5].height = 24, 36

    n = len(mines)
    heures = LineChart()
    heures.add_data(
        Reference(series, min_col=2 + n, max_col=1 + 2 * n, min_row=4, max_row=fin_series),
        titles_from_data=True,
    )
    cuivre = LineChart()
    cuivre.add_data(
        Reference(series, min_col=2, max_col=1 + n, min_row=4, max_row=fin_series),
        titles_from_data=True,
    )
    secours = BarChart()
    secours.grouping, secours.overlap, secours.gapWidth = "stacked", 100, 60
    secours.add_data(
        Reference(series, min_col=9, max_col=10, min_row=4, max_row=fin_series),
        titles_from_data=True,
    )
    for g in (heures, cuivre, secours):
        g.set_categories(annees)
    style_graphique(cuivre, "Cuivre produit par an", "tonnes", "A7", ws)
    style_graphique(heures, "Heures sans réseau par jour", "heures", "H7", ws)
    style_graphique(secours, "Énergie de secours et solaire", "GWh", "A25", ws, 29.6)
    ecrire(ws, "A43", "2026 s'arrête au 15 décembre. Données fictives.", 9, couleur=GRIS)
