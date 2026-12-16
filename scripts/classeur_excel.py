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

# Paramètres économiques à fournir par la mine : clé, valeur d'exemple, unité, explication
PARAMETRES = [
    ("prix_cuivre_usd_t", 9300, "$/t", "Prix de vente du cuivre"),
    ("cout_minerai_usd_t", 58, "$/t", "Coût total par tonne de minerai, sans coupure"),
    ("part_couts_fixes", 0.35, "0 à 1", "Part du coût payée même à l'arrêt"),
    ("prix_reseau_usd_kwh", 0.10, "$/kWh", "Prix de l'électricité du réseau"),
    ("prix_diesel_usd_kwh", 0.80, "$/kWh", "Coût de l'électricité des générateurs"),
    ("prix_solaire_usd_kwh", 0.08, "$/kWh", "Coût de l'électricité solaire"),
]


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


def feuille_simulateur(wb):
    ws = feuille(
        wb,
        "Simulateur",
        "Simulateur de seuil de rentabilité",
        "Modifiez les cellules jaunes : les résultats se recalculent. Valeurs d'exemple, à remplacer.",
        8,
    )
    entrees = [
        ("Prix du cuivre", 9300, "$/t", "#,##0", "Valeur simulée fin 2026"),
        ("Coût total du minerai", 58, "$/t", "#,##0.0", "Valeur simulée fin 2026"),
        ("Récupération du cuivre", 0.84, "", "0.0%", "Valeur simulée fin 2026"),
        ("Part de coûts fixes", 0.35, "", "0%", "Hypothèse : à prendre dans la comptabilité"),
        ("Temps sans réseau", 0.15, "", "0%", "Hypothèse"),
        ("Usine alimentée par le secours", 0.4, "", "0%", "Hypothèse : part qui tourne encore"),
        ("Énergie par tonne traitée", 36, "kWh/t", "#,##0", "Valeur du simulateur"),
        ("Prix du réseau", 0.1, "$/kWh", "0.00", "Hypothèse"),
        (
            "Prix du secours",
            0.8,
            "$/kWh",
            "0.00",
            "Diesel en RDC, 2026 : energytransitionafrica.com",
        ),
    ]
    ecrire(ws, "A4", "VOS DONNÉES", 11, True, CUIVRE)
    entetes(ws, 5, ["Paramètre", "Valeur", "Unité", "Source ou hypothèse"])
    for i, (nom, v, unite, fmt, source) in enumerate(entrees, 6):
        ecrire(ws, f"A{i}", nom)
        ecrire(ws, f"B{i}", v, 11, True, "0000FF", fmt).fill = fond("FFF6C2")
        ecrire(ws, f"C{i}", unite, couleur=GRIS, aligne=Alignment(indent=1))
        ecrire(ws, f"D{i}", source, couleur=GRIS)
        for j in range(1, 5):
            ws.cell(i, j).border = TRAIT
    pour_cent = DataValidation(
        type="decimal", operator="between", formula1="0", formula2="0.99", showErrorMessage=True
    )
    pour_cent.error = "Entrez un pourcentage entre 0 et 99 %."
    positif = DataValidation(
        type="decimal", operator="greaterThan", formula1="0", showErrorMessage=True
    )
    positif.error = "Entrez un nombre supérieur à 0."
    for dv, plages in ((pour_cent, ("B8:B11",)), (positif, ("B6:B7", "B12:B14"))):
        ws.add_data_validation(dv)
        for plage in plages:
            dv.add(plage)

    ecrire(ws, "A17", "RÉSULTATS", 11, True, CUIVRE)
    entetes(ws, 18, ["Résultat", "Valeur", "Unité", "Lecture"])
    sorties = [
        ("Capacité disponible", "=1-B10*(1-B11)", "", "0.0%", "Hors pertes au redémarrage"),
        ("Part du minerai traitée en secours", "=B10*B11/B19", "", "0.0%", "Énergie plus chère"),
        ("Surcoût moyen d'énergie", "=B20*B12*(B14-B13)", "$/t", "0.00", "Réparti sur le minerai"),
        ("Seuil avec un courant stable", "=B7/(B6*B8)", "% Cu", "0.000%", "Référence"),
        (
            "Seuil avec les coupures",
            "=(B7*(1-B9+B9/B19)+B21)/(B6*B8)",
            "% Cu",
            "0.000%",
            "Valable si l'usine limite la production",
        ),
        ("Hausse du seuil", "=B23/B22-1", "", "0.0%", "Plus elle est forte, plus on jette"),
        (
            "Seuil pendant les heures de secours",
            "=(B7*(1-B9)+B12*(B14-B13))/(B6*B8)",
            "% Cu",
            "0.000%",
            "Coûts variables seuls : sous ce seuil, attendre le réseau",
        ),
    ]
    for i, (nom, f, unite, fmt, note) in enumerate(sorties, 19):
        ecrire(ws, f"A{i}", nom, gras=i in (23, 24))
        ecrire(ws, f"B{i}", f, 11, True, CUIVRE if i in (23, 24) else NUIT, fmt)
        ecrire(ws, f"C{i}", unite, couleur=GRIS, aligne=Alignment(indent=1))
        ecrire(ws, f"D{i}", note, couleur=GRIS)
        for j in range(1, 5):
            ws.cell(i, j).border = TRAIT
    for col, largeur in zip("ABCD", (38, 15, 11, 58), strict=True):
        ws.column_dimensions[col].width = largeur


def ecrire_apercu(sortie, con):
    wb = Workbook()
    wb.remove(wb.active)
    accueil = feuille(
        wb, "Accueil", "KUPREA", "Le minerai fantôme : ce que les coupures de courant coûtent", 4
    )
    bord = feuille(
        wb, "Tableau de bord", "Tableau de bord", "Trois mines fictives, de 2008 à 2026", 14
    )
    s = synthese(con)
    ws = feuille(
        wb, "Synthèse", "Synthèse annuelle", "Totaux calculés sur toute la base, pas un extrait", 9
    )
    noms = ["Mine", "Année", "Jours", "Minerai traité (t)", "Cuivre produit (t)"]
    noms += ["Heures sans réseau", "Réseau (MWh)", "Diesel (MWh)", "Solaire (MWh)"]
    fin = tableau(ws, s, noms=noms)
    for i in range(5, fin + 1):
        ws.cell(i, 6).number_format = "#,##0.0"
    feuille_simulateur(wb)
    series, mines, fin_series = feuille_series(wb, s, fin)
    feuille_tableau_de_bord(wb, bord, series, mines, fin_series, fin)

    liens = [
        ("Tableau de bord", "Indicateurs et graphiques", None),
        ("Synthèse", "Une ligne par mine et par an", len(s)),
        ("Simulateur", "Entrez vos coûts et vos coupures, lisez votre seuil", None),
        ("Séries", "Chiffres des graphiques", None),
    ]
    for table, description in TABLES.items():
        d = con.execute(
            f"SELECT * FROM {table} USING SAMPLE reservoir({LIGNES_EXTRAIT} ROWS) REPEATABLE (1)"
        ).df()
        total = con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        d = d.sort_values(list(d.columns[:2]), ignore_index=True)
        mention = "Table complète" if len(d) == total else f"Extrait au hasard de {len(d)} lignes"
        sous_titre = f"{description}. {mention} sur {total:,}".replace(",", " ")
        x = feuille(
            wb, table, table.replace("_", " ").capitalize(), sous_titre, len(d.columns), GRIS
        )
        tableau(x, d)
        liens.append((table, description, total))

    ecrire(accueil, "A4", "Données fictives.", 11, True, CUIVRE)
    ecrire(
        accueil,
        "A5",
        "Les mines, les prix et les coupures sont simulés. Ils ne décrivent aucune entreprise réelle.",
    )
    entetes(accueil, 7, ["Feuille", "Contenu", "Lignes dans la base"])
    for i, (nom, description, total) in enumerate(liens, 8):
        c = ecrire(accueil, f"A{i}", nom, 10, True, CUIVRE)
        c.hyperlink = f"#'{nom}'!A1"
        c.font = Font(name=POLICE, size=10, bold=True, color=CUIVRE, underline="single")
        ecrire(accueil, f"B{i}", description)
        ecrire(accueil, f"C{i}", total, fmt="#,##0")
        for j in range(1, 4):
            accueil.cell(i, j).border = TRAIT
        accueil.row_dimensions[i].height = 19
    bas = 9 + len(liens)
    ecrire(accueil, f"A{bas}", "Kuprea 1.0.0, recherche de Yannick Magayane", 9, couleur=GRIS)
    for col, largeur in zip("ABCD", (26, 58, 22, 10), strict=True):
        accueil.column_dimensions[col].width = largeur
    wb.save(sortie / "apercu_kuprea.xlsx")


def ecrire_modele(sortie):
    """Fichier à remplir par une entreprise : une ligne par mine et par jour."""
    exemple = pd.DataFrame(
        {
            "date": pd.to_datetime(["2026-01-01", "2026-01-02", "2026-01-03"]),
            "mine": ["EXEMPLE", "EXEMPLE", "EXEMPLE"],
            "minerai_traite_t": [22100, 18400, 20950],
            "teneur_entree_cu_pct": [2.1, 2.0, 2.2],
            "cuivre_produit_t": [385.0, 301.0, 382.0],
            "heures_sans_reseau": [0.0, 5.5, 1.5],
            "energie_reseau_kwh": [795000, 560000, 725000],
            "energie_diesel_kwh": [0, 70000, 18000],
            "energie_solaire_kwh": [0, 32000, 11000],
        }
    )
    aide = [
        ("date", "oui", "Jour de production, au format JJ/MM/AAAA"),
        ("mine", "oui", "Nom ou code de la mine"),
        ("minerai_traite_t", "oui", "Tonnes passées à l'usine"),
        ("teneur_entree_cu_pct", "oui", "Teneur en cuivre à l'entrée de l'usine, en %"),
        ("cuivre_produit_t", "oui", "Tonnes de cuivre contenues dans le produit"),
        ("heures_sans_reseau", "oui", "Heures sans courant du réseau, de 0 à 24"),
        ("energie_reseau_kwh", "non", "Énergie achetée au réseau"),
        ("energie_diesel_kwh", "non", "Énergie des générateurs ; 0 s'il n'y en a pas"),
        ("energie_solaire_kwh", "non", "Énergie des panneaux solaires ; 0 s'il n'y en a pas"),
    ]
    dossier = sortie / "modele_import"
    dossier.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    wb.remove(wb.active)
    ws = feuille(wb, "Mode d'emploi", "Importer vos données", "Une ligne par mine et par jour", 3)
    for i, texte in enumerate(
        (
            "1. Ouvrez la feuille « donnees » et effacez les trois lignes d'exemple.",
            "2. Collez vos valeurs sans changer les titres de la première ligne.",
            "3. Dans la feuille « parametres », remplacez les valeurs jaunes par les vôtres.",
            "4. Enregistrez dans donnees/entreprise/ : ce dossier n'est jamais publié.",
            "5. Lancez : uv run scripts/analyser_mine.py donnees/entreprise/votre_fichier.xlsx",
        ),
        4,
    ):
        ecrire(ws, f"A{i}", texte)
    entetes(ws, 10, ["Colonne", "Obligatoire", "Explication"])
    for i, ligne in enumerate(aide, 11):
        for col, v in zip("ABC", ligne, strict=True):
            ecrire(ws, f"{col}{i}", v, gras=col == "A").border = TRAIT
    for col, largeur in zip("ABC", (28, 14, 62), strict=True):
        ws.column_dimensions[col].width = largeur

    d = wb.create_sheet("donnees")
    d.sheet_properties.tabColor = CUIVRE
    tableau(d, exemple, ligne=1, noms=list(exemple.columns))
    for ligne in d.iter_rows(min_row=2, max_row=4):
        for c in ligne:
            c.font, c.fill = Font(name=POLICE, size=10, color="0000FF"), fond("FFF6C2")
    for j, nom in enumerate(exemple.columns, 1):
        d.column_dimensions[lettre(j)].width = len(nom) + 6
    regles = [("F2:F20000", 0, 24, "De 0 à 24 heures."), ("D2:D20000", 0, 100, "De 0 à 100 %.")]
    for plage, mini, maxi, message in regles:
        dv = DataValidation(
            type="decimal", formula1=str(mini), formula2=str(maxi), showErrorMessage=True
        )
        dv.error = message
        dv.add(plage)
        d.add_data_validation(dv)
    x = wb.create_sheet("parametres")
    x.sheet_properties.tabColor = CUIVRE
    colonnes = ["parametre", "valeur", "unite", "explication"]
    tableau(x, pd.DataFrame(PARAMETRES, columns=colonnes), ligne=1, noms=colonnes)
    for i in range(2, len(PARAMETRES) + 2):
        c = x.cell(i, 2)
        c.font, c.fill, c.number_format = (
            Font(name=POLICE, size=10, color="0000FF"),
            fond("FFF6C2"),
            "General",
        )
    for col, largeur in zip("ABCD", (28, 14, 12, 50), strict=True):
        x.column_dimensions[col].width = largeur
    wb.save(dossier / "modele_kuprea.xlsx")
    exemple.to_csv(dossier / "modele_kuprea.csv", index=False)


def ecrire_classeurs(sortie):
    with duckdb.connect(str(sortie / "kuprea.duckdb"), read_only=True) as con:
        ecrire_apercu(sortie, con)
    ecrire_modele(sortie)


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--donnees", type=Path, default=Path(__file__).parents[1] / "donnees")
    ecrire_classeurs(a.parse_args().donnees)
