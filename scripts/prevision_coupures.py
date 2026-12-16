"""Prévoit les coupures du lendemain et choisit la meilleure fenêtre de maintenance.

Décision prise chaque jour à 18 h : seules les heures déjà écoulées sont utilisées. Le modèle est
appris sur certaines zones et évalué sur d'autres zones, à une période postérieure.
"""

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

HEURE_DECISION = 18
RETARDS = (2, 3, 4, 5, 6, 7, 14, 21, 28)  # en jours
PREMIER_JOUR = 31  # jours d'historique nécessaires


def serie_horaire(coupures, debut, fin):
    """Part de chaque heure sans courant, par zone : tableau (zones, jours, 24).

    `coupures` contient `area_name`, `start` et `end` (heure locale). Les intervalles qui se
    chevauchent ne sont comptés qu'une fois.
    """
    debut, fin = pd.Timestamp(debut), pd.Timestamp(fin)
    minutes = int((fin - debut).total_seconds() // 60)
    zones = sorted(coupures.area_name.unique())
    sortie = np.zeros((len(zones), minutes // 1440, 24), "float32")
    groupes = coupures.groupby("area_name")
    for i, zone in enumerate(zones):
        d = groupes.get_group(zone)
        a = ((d.start - debut).dt.total_seconds() // 60).clip(0, minutes).astype(int)
        b = ((d.end - debut).dt.total_seconds() // 60).clip(0, minutes).astype(int)
        variation = np.zeros(minutes + 1, "int32")
        np.add.at(variation, a.to_numpy(), 1)
        np.add.at(variation, b.to_numpy(), -1)
        coupe = np.cumsum(variation[:-1]) > 0
        sortie[i] = coupe.reshape(-1, 24, 60).mean(axis=2)
    return zones, sortie


def variables(h, jour, dates):
    """Variables connues la veille à 18 h pour prévoir les 24 heures de `jour`, toutes zones."""
    if jour < PREMIER_JOUR:
        raise ValueError(f"Il faut au moins {PREMIER_JOUR} jours d'historique.")
    n = len(h)
    veille = h[:, jour - 1].copy()
    veille[:, HEURE_DECISION:] = np.nan  # pas encore arrivé au moment de décider
    colonnes = [veille, *(h[:, jour - r] for r in RETARDS)]
    mois_avant = dates[jour] - pd.DateOffset(months=1)
    k = (mois_avant - dates[0]).days
    colonnes.append(h[:, k] if k >= 0 else np.full((n, 24), np.nan))
    for largeur in (7, 28):
        colonnes.append(h[:, jour - 1 - largeur : jour - 1].mean(axis=1))
    lisse = h[:, jour - 2]
    colonnes += [np.roll(lisse, 1, axis=1), np.roll(lisse, -1, axis=1)]
    # Intensité récente : 24 dernières heures connues, puis 3 et 7 jours
    depuis = h[:, jour - 2, HEURE_DECISION:].sum(1) + h[:, jour - 1, :HEURE_DECISION].sum(1)
    recent = [depuis, h[:, jour - 4 : jour - 1].sum((1, 2)), h[:, jour - 8 : jour - 1].sum((1, 2))]
    colonnes += [np.repeat(r[:, None], 24, axis=1) for r in recent]
    colonnes.append(np.tile(np.arange(24), (n, 1)))
    colonnes += [np.full((n, 24), v) for v in (dates[jour].dayofweek, dates[jour].day)]
    return np.stack(colonnes, axis=-1).reshape(n * 24, -1).astype("float32")


def apprendre(h, dates, jours, graine=0):
    x = np.concatenate([variables(h, j, dates) for j in jours])
    y = np.concatenate([h[:, j].ravel() for j in jours])
    modele = HistGradientBoostingRegressor(
        max_iter=300,
        learning_rate=0.06,
        max_leaf_nodes=63,
        min_samples_leaf=200,
        l2_regularization=1.0,
        early_stopping=False,
        random_state=graine,
    )
    return modele.fit(x, y)


def predire(modele, h, dates, jour):
    return modele.predict(variables(h, jour, dates)).reshape(len(h), 24).clip(0, 1)


def meilleure_fenetre(score, duree):
    """Heure de début de la fenêtre de `duree` heures qui a le plus grand score, par zone."""
    return fenetres(score, duree).argmax(axis=1)


def fenetres(valeur, duree):
    """Somme de `valeur` sur chaque fenêtre de `duree` heures contenue dans la journée."""
    cumul = np.concatenate([np.zeros((len(valeur), 1)), np.cumsum(valeur, axis=1)], axis=1)
    return cumul[:, duree:] - cumul[:, :-duree]
