"""Prévoit les coupures du lendemain et choisit la meilleure fenêtre de maintenance.

Décision prise chaque jour à 18 h : seules les heures déjà écoulées sont utilisées.

- Méthode adaptative (retenue) : 31 règles de répétition sont suivies en continu. Pour chaque zone,
  on applique celle qui a le mieux réussi récemment. Il faut l'historique de la zone.
- Règle fixe (comparaison) : la même sélection, faite une seule fois avant la période de test.
- Modèle de boosting (comparaison) : avec ou sans l'historique du distributeur jugé.
"""

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

HEURE_DECISION = 18
RETARDS = (2, 3, 4, 5, 6, 7, 14, 21, 28)  # en jours
PREMIER_JOUR = 31  # jours d'historique nécessaires
CYCLES = tuple(range(2, 32))  # périodes de répétition testées, en jours
DEBUT_REGLES = 70  # premier jour où toutes les règles peuvent être calculées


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


def meilleure_fenetre(score, duree):
    """Heure de début de la fenêtre de `duree` heures qui a le plus grand score, par zone."""
    return fenetres(score, duree).argmax(axis=1)


def fenetres(valeur, duree):
    """Somme de `valeur` sur chaque fenêtre de `duree` heures contenue dans la journée."""
    cumul = np.concatenate([np.zeros((len(valeur), 1)), np.cumsum(valeur, axis=1)], axis=1)
    return cumul[:, duree:] - cumul[:, :-duree]


def predire_periode(modele, h, dates, jours):
    """Prévisions pour plusieurs jours : tableau (zones, jours, 24)."""
    x = np.stack([variables(h, j, dates) for j in jours])
    y = modele.predict(x.reshape(-1, x.shape[-1])).clip(0, 1)
    return y.reshape(len(jours), len(h), 24).transpose(1, 0, 2)


def score_mois(h, dates, jour, nombre=12):
    """Moyenne du même jour du mois, sur les mois précédents disponibles."""
    indices = [
        (dates[jour] - pd.DateOffset(months=m) - dates[0]).days for m in range(1, nombre + 1)
    ]
    return np.mean([h[:, i] for i in indices if i >= 0], axis=0)


def score_cycle(h, jour, periode, longueur=56):
    """Moyenne des jours situés `periode` jours plus tôt, 2 fois plus tôt, etc."""
    indices = [
        i for i in range(jour - periode, max(jour - max(longueur, 2 * periode), 0) - 1, -periode)
    ]
    return np.mean([h[:, i] for i in indices if i <= jour - 2], axis=0)


def couverture(h, jour, debut, duree):
    """Heures de coupure qui tombent dans la fenêtre choisie, par zone."""
    return fenetres(h[:, jour], duree)[np.arange(len(h)), debut]


def choix_adaptatif(gains, fenetre=60):
    """Pour chaque zone et chaque jour, choisit la méthode qui a le mieux réussi récemment.

    `gains` : tableau (méthodes, zones, jours). Seuls les jours jusqu'à l'avant-veille comptent,
    car la veille n'est pas terminée au moment de décider.
    """
    cumul = np.concatenate([np.zeros((*gains.shape[:2], 1)), np.cumsum(gains, axis=2)], axis=2)
    jours = np.arange(gains.shape[2])
    fin = np.maximum(jours - 1, 0)
    return (cumul[:, :, fin] - cumul[:, :, np.maximum(fin - fenetre, 0)]).argmax(axis=0)


def choix_fixe(gains, debut):
    """Pour chaque zone, la règle qui a le mieux réussi avant le jour d'indice `debut`.

    La veille du premier jour est exclue, car elle n'est pas terminée au moment de décider.
    """
    meilleure = gains[:, :, : debut - 1].sum(axis=2).argmax(axis=0)
    return np.repeat(meilleure[:, None], gains.shape[2], axis=1)


def score_horaire(h, jour, fenetre=60):
    """Fréquence de coupure de chaque heure, sur les `fenetre` derniers jours complets."""
    return h[:, max(jour - 1 - fenetre, 0) : jour - 1].mean(axis=1)


def intervalle_groupe(x, groupes, periodes, tirages=2000, graine=0):
    """Intervalle à 95 % d'une moyenne (zones, jours), par double bootstrap.

    On tire au hasard des groupes de zones entiers ET des périodes entières : deux zones du même
    distributeur, ou deux jours de la même semaine, ne sont pas indépendants.
    """
    groupes, periodes = np.asarray(groupes), np.asarray(periodes)
    g, p = np.unique(groupes), np.unique(periodes)
    somme = np.array([[x[groupes == a][:, periodes == b].sum() for b in p] for a in g])
    nombre = np.array([[(groupes == a).sum() * (periodes == b).sum() for b in p] for a in g])
    hasard, sortie = np.random.default_rng(graine), []
    for _ in range(tirages):
        i = np.ix_(hasard.integers(0, len(g), len(g)), hasard.integers(0, len(p), len(p)))
        sortie.append(somme[i].sum() / nombre[i].sum())
    return np.percentile(sortie, [2.5, 97.5])


def gains_des_regles(h, dates, duree):
    """Heures couvertes par chaque règle : (méthodes, zones, jours à partir de DEBUT_REGLES).

    La méthode 0 répète le même jour du mois ; la méthode k répète un cycle de CYCLES[k - 1] jours.
    """
    jours = range(DEBUT_REGLES, len(dates))
    gains = np.zeros((1 + len(CYCLES), len(h), len(jours)))
    for a, j in enumerate(jours):
        scores = [score_mois(h, dates, j), *(score_cycle(h, j, p) for p in CYCLES)]
        for k, score in enumerate(scores):
            gains[k, :, a] = couverture(h, j, meilleure_fenetre(score, duree), duree)
    return gains


def appliquer_choix(gains, choix):
    return np.take_along_axis(gains, choix[None], axis=0)[0]
