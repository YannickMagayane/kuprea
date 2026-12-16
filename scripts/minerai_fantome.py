"""Formules du « minerai fantôme » : le seuil de rentabilité quand le courant manque.

Formule de type Lane pour une usine qui limite la production : les coûts fixes (par heure) sont
étalés sur moins de tonnes quand la disponibilité baisse. Si l'usine n'est PAS le goulot
d'étranglement, ce terme ne s'applique pas et `part_fixe` doit valoir 0.
"""

import numpy as np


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
