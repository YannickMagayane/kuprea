# Kuprea 1.0.0

**Combien de cuivre devient un déchet parce que le courant est coupé ?** Kuprea mesure l'effet des
coupures de courant, du secours diesel et du solaire sur la production et le seuil de rentabilité
d'une mine. La bonne roche jetée à cause du courant est le « minerai fantôme ».
Projet de recherche indépendant de Yannick Magayane.

Le nom vient du latin *cupreus*, « fait de cuivre ». Il se prononce « cou-pré-a ».

> **Données fictives.** Le territoire, les mines, les prix et les résultats sont simulés.
> Ils ne décrivent aucun lieu, aucune entreprise ni aucun cours réel.

État : données et premier notebook terminés. Restent le test sur des données réelles et l'import
Excel/CSV.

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

```bash
uv run --with jupyterlab jupyter lab notebooks/01_minerai_fantome.ipynb
```

Il faut générer les données avant de l'exécuter.
