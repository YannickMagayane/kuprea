# Kuprea 1.0.0

*[English version](README.md)*

**Combien de cuivre devient un déchet parce que le courant est coupé ?** Kuprea mesure l'effet des
coupures de courant, du secours diesel et du solaire sur la production et le seuil de rentabilité
d'une mine. La bonne roche jetée à cause du courant est le « minerai fantôme ».
Projet de recherche indépendant de Yannick Magayane.

Le nom vient du latin *cupreus*, « fait de cuivre ». Il se prononce « cou-pré-a ».

> **Données fictives.** Le territoire, les mines, les prix et les résultats sont simulés.
> Ils ne décrivent aucun lieu, aucune entreprise ni aucun cours réel. Le second notebook utilise, lui,
> un vrai gisement de cuivre et de vrais calendriers de délestage.

État : simulation, tests sur données réelles publiques et analyse du fichier d'une mine terminés.
Reste à analyser les données d'une vraie mine.

## Installation et génération

```bash
uv sync
uv run scripts/generer_donnees.py      # de 1 min 30 à 3 min, 2,1 Go de mémoire, 33,7 millions de lignes
uv run pytest
```

Options : `--graine 42` (résultat reproductible), `--echelle 0.05` (version réduite),
`--sortie donnees`.

## Notebooks

`notebooks/01_minerai_fantome.ipynb` : coupures, redémarrage, diesel et solaire, seuil corrigé,
originalité et limites. Version à lire dans un navigateur : `01_minerai_fantome.html`.

`notebooks/02_donnees_reelles.ipynb` : vrai gisement (KD, Arizona) et prévision de vrais délestages
(Afrique du Sud). La méthode adaptative couvre
0,97 h de coupure par jour, contre 0,63 h pour la règle du même jour du mois et 1,13 h au maximum.
Le meilleur cycle de chaque zone, figé avant le test, fait aussi bien : le gain vient du bon rythme.
Télécharger d'abord : `uv run scripts/telecharger_reel.py`.

```bash
uv run --with jupyterlab jupyter lab notebooks/
```

## Tableau de bord et article

- Tableau de bord interactif : ouvrir `notebooks/tableau_de_bord.html` dans un navigateur.
- Article (prépublication, non évaluée par des pairs) : [français](article/kuprea_fr.pdf),
  [anglais](article/kuprea_en.pdf). Pour le recompiler : `uv run scripts/article.py --pdf` (LaTeX requis).

## Analyser sa propre mine

Remplir `donnees/modele_import/modele_kuprea.xlsx`, l'enregistrer dans `donnees/entreprise/`, puis :

```bash
uv run scripts/analyser_mine.py donnees/entreprise/ma_mine.xlsx
```

Le programme signale les lignes à corriger et écrit un rapport Excel. Rien n'est envoyé sur Internet.

Il faut générer les données avant de l'exécuter.

## Hypothèses sur les coupures

L'usine limite la production. Les constantes sont en tête de `scripts/generer_donnees.py` :
capacité de 22 400 t/jour, pile d'attente de 3 jours, redémarrage en 60 minutes, 4,5 points de
récupération perdus au redémarrage, réseaux plus ou moins fiables selon la mine. Les générateurs et
les panneaux solaires (`SECOURS`) alimentent de 30 à 50 % de l'usine pendant une coupure.

## Fichiers produits dans `donnees/`

| Fichier | Rôle |
|---|---|
| `kuprea.duckdb` | Base optimisée pour l'analyse |
| `brutes/*.parquet` | Tables sources compressées |
| `apercu_kuprea.xlsx` | Tableau de bord, synthèse, simulateur de seuil et extraits de 1 000 lignes |
| `modele_import/` | Modèle Excel/CSV à remplir par une entreprise |
| `verite/*.parquet` | Réponses cachées, **réservées à l'évaluation**, jamais à l'entraînement |

## Tables

Période : du 1er janvier 2006 au 15 décembre 2026.

| Table | Contenu |
|---|---|
| `zones` | 62 500 zones de 200 m : roche, failles, routes, couverture, géophysique |
| `echantillons_sol` | Analyses de sol (cuivre, cobalt) |
| `forages`, `carottes` | Trous de forage et analyses tous les 1,5 m |
| `decisions` | Découverte ou abandon d'une zone |
| `marche_mensuel` | Prix, coûts et teneur de coupure simulés |
| `camions` | Un trajet par ligne |
| `usine_minute` | Usine minute par minute, coupures de courant comprises |
| `pannes` | Arrêts d'équipements |
| `secours_electrique` | Générateurs et panneaux solaires installés |
| `production_jour`, `resume_zone` | Résumés précalculés |

Pour refaire seulement les fichiers Excel : `uv run scripts/classeur_excel.py`.

Les données d'entreprise se placent dans `donnees/entreprise/`, exclu de Git.

## Licence

Apache 2.0, voir `LICENSE`. Utilisation gratuite, y compris par une entreprise.

Les données réelles ne sont pas incluses et gardent leurs conditions : KD est réservé à l'usage
académique, et les délestages sont en CC BY-NC-SA 4.0 (**non commercial**). Un usage commercial doit
s'appuyer sur les données du client.
