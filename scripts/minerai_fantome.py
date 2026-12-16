"""Formules du « minerai fantôme » : le seuil de rentabilité quand le courant manque.

Formule de type Lane pour une usine qui limite la production : les coûts fixes (par heure) sont
étalés sur moins de tonnes quand la disponibilité baisse. Si l'usine n'est PAS le goulot
d'étranglement, ce terme ne s'applique pas et `part_fixe` doit valoir 0.
"""

import numpy as np
from scipy.special import ndtr


def seuil_pct(cout_usd_t, prix_usd_t, recuperation, disponibilite=1.0, part_fixe=0.0, surcout=0.0):
    """Teneur de coupure, en % de cuivre.

    `cout_usd_t` est le coût total par tonne de minerai à pleine disponibilité. `surcout` est le
    coût d'énergie ajouté par tonne (diesel plus cher que le réseau), en $/t.
    """
    if np.any(np.asarray(disponibilite) <= 0) or np.any(np.asarray(disponibilite) > 1):
        raise ValueError("La disponibilité doit être dans ]0, 1].")
    if not 0 <= part_fixe <= 1:
        raise ValueError("La part de coûts fixes doit être dans [0, 1].")
    cout = cout_usd_t * (1 - part_fixe + part_fixe / np.asarray(disponibilite)) + surcout
    return 100 * cout / (prix_usd_t * np.asarray(recuperation))


def metal_au_dessus(seuil, moyenne, dispersion):
    """Part du métal au-dessus d'un seuil, pour des teneurs lognormales.

    `moyenne` est la teneur moyenne et `dispersion` l'écart-type du logarithme.
    """
    mu = np.log(moyenne) - dispersion**2 / 2
    return ndtr((mu + dispersion**2 - np.log(seuil)) / dispersion)


def part_fantome(seuil_stable, seuil_reel, moyenne, dispersion):
    """Part du métal rentable avec un courant stable, mais perdue au seuil réel."""
    stable = metal_au_dessus(seuil_stable, moyenne, dispersion)
    return 1 - metal_au_dessus(seuil_reel, moyenne, dispersion) / stable


def politique_lane(teneurs, tonnes, seuil, capacite, part_fixe, taux, disponibilite=1.0, pas=2000):
    """Politique de Lane quand l'usine limite la production : le coût d'opportunité est compté.

    Traiter une tonne pauvre retarde le minerai riche suivant. La teneur de coupure optimale vaut
    donc [coût variable + (coûts fixes annuels + taux x valeur restante) / débit] / (prix x récup.).
    Sans actualisation (`taux` = 0), on retrouve `seuil_pct`.

    `teneurs` en % et `tonnes` décrivent les blocs, supposés répartis de la même façon dans tout le
    gisement. `seuil` est la teneur d'équilibre avec un courant stable, en %. `capacite` est en
    tonnes par an. Les montants sont exprimés en unités de teneur : le prix se simplifie.
    """
    teneurs, tonnes = np.asarray(teneurs, float), np.asarray(tonnes, float)
    grille = np.arange(seuil, teneurs.max(), 0.001)
    t = np.array([tonnes[teneurs >= g - 1e-9].sum() for g in grille])
    metal = np.array([(tonnes * teneurs)[teneurs >= g - 1e-9].sum() for g in grille])
    fixe = part_fixe * seuil * capacite
    debit = capacite * disponibilite
    valeur, traite, choix = 0.0, 0.0, []
    for _ in range(pas):  # de la fin de la mine vers son début
        gain = metal - t * (seuil * (1 - part_fixe) + (fixe + taux * valeur) / debit)
        k = gain.argmax()
        valeur += gain[k] / pas
        traite += metal[k] / pas
        choix.append(grille[k])
    return {"cuivre": traite / 100, "seuil_debut": choix[-1], "seuil_fin": choix[0]}
