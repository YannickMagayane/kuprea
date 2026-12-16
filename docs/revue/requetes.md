# Requêtes de la revue d'antériorité

Date : 16 décembre 2026. Bases : OpenAlex (titre et résumé) et arXiv.
Au plus 25 résultats lus par requête OpenAlex. Recherche non exhaustive : brevets, rapports
d'entreprise et littérature non anglophone peu couverts.

| Requête | Texte |
|---|---|
| A cause échec forage | `("mineral exploration") AND (drillhole OR "drill hole" OR drilling) AND ("failure cause" OR "reasons for failure" OR "too shallow" OR "missed target" OR "failed to test")` |
| B non-détection | `("mineral exploration" OR "mineral deposit") AND (drilling OR drillhole) AND ("imperfect detection" OR "non-detection" OR "detection probability" OR "probability of detection")` |
| C identifiabilité | `("mineral exploration" OR prospectivity) AND (identifiability OR identifiable OR "non-identifiable") AND (drilling OR drillhole OR deposit)` |
| D réévaluation abandons | `("mineral exploration") AND (abandoned OR relinquished OR "historical drilling") AND (reassessment OR "re-evaluation" OR reanalysis) AND ("machine learning" OR Bayesian)` |
| E faux négatifs | `("mineral exploration" OR "mineral prospectivity") AND ("false negative" OR "false negatives" OR "type II error") AND (drilling OR drillhole)` |
| F abstention | `("mineral prospectivity" OR "mineral exploration") AND (abstention OR "selective prediction" OR "reject option" OR conformal)` |
| G théorie de la recherche | `("search theory" OR "geometric probability") AND (drilling OR drillhole) AND (orebody OR "ore body" OR deposit)` |
| TEMOIN prospectivité | `"mineral prospectivity"` |
| TEMOIN POMDP | `"mineral exploration" AND "partially observable"` |
| H forage stérile | `(drilling OR drillhole OR drillholes OR "drill holes") AND ("barren holes" OR "barren drill holes" OR "dry holes" OR "unsuccessful drilling" OR "negative drill holes") AND (mineral OR ore OR deposit)` |
| I forage inefficace | `(mineral OR ore) AND ("ineffective drilling" OR "drilling effectiveness" OR "effective drilling" OR "inadequately tested" OR "insufficient depth") AND exploration` |
| J post-mortem | `("mineral exploration" OR "exploration drilling" OR "exploration wells") AND ("post-mortem" OR "post-drill" OR "failure analysis" OR "dry hole analysis")` |
| K gisement manqué | `("missed deposits" OR "missed deposit" OR "missed ore" OR "overlooked deposits" OR "missed discovery") AND exploration` |
| L probabilité d'interception | `("probability of intersecting" OR "probability of hitting" OR "intersection probability" OR "detecting elliptical targets" OR "drilling pattern") AND (ore OR deposit OR target) AND exploration` |
| M maturité | `("exploration maturity" OR "exploration effectiveness" OR "exploration search space") AND mineral` |

## Minerai fantôme (16 décembre 2026)

| Requête | Résultats | Texte |
|---|---|---|
| TEMOIN coupure | 514 | `"cut-off grade" AND (mine OR mining)` |
| N1 coupure+courant | 1 | `("cut-off grade" OR "cutoff grade") AND ("power outage" OR "power outages" OR "load shedding" OR "electricity supply" OR "power supply reliability" OR "unreliable electricity" OR "power interruptions" OR "electricity reliability")` |
| N2 réserves+courant | 7 | `("ore reserve" OR "ore reserves" OR "mineral reserves" OR "mineral resources") AND ("power outage" OR "power outages" OR "load shedding" OR "electricity supply" OR "power supply reliability" OR "unreliable electricity" OR "power interruptions" OR "electricity reliability") AND (mine OR mining)` |
| N3 énergie+teneur de coupure | 13 | `("cut-off grade" OR "cutoff grade") AND (energy OR electricity) AND (optimization OR optimisation OR uncertainty)` |
| N4 usine+coupures | 180 | `(flotation OR concentrator OR "mineral processing" OR leaching) AND ("power outage" OR "power outages" OR "load shedding" OR "power interruptions" OR "power failure")` |
| N5 mines+coupures | 31 | `(mining OR mines OR copper) AND ("power outages" OR "load shedding") AND (Congo OR Zambia OR "South Africa" OR Africa) AND (cost OR production OR productivity)` |
| N6 arrêts+teneur de coupure | 6 | `("cut-off grade" OR "cutoff grade") AND (downtime OR "equipment failure" OR availability OR throughput) AND stochastic` |
| N7 biais décisions | 3 | `("mineral exploration" OR "exploration geologists") AND ("cognitive bias" OR "inverse reinforcement learning" OR "revealed preference" OR "sunk cost")` |
| P1 coupure+électricité large | 7 | `("cut-off grade" OR "cutoff grade" OR "cut-off grades" OR "cutoff grades" OR "break-even grade") AND (electricity OR "power supply" OR "power shortage" OR "power shortages" OR "energy supply" OR "energy cost" OR "energy costs" OR "energy price" OR "power cost" OR "power costs")` |
| P2 coupure+capacité variable | 19 | `("cut-off grade" OR "cutoff grade" OR "cut-off grades" OR "cutoff grades" OR "break-even grade") AND ("variable capacity" OR "variable capacities" OR "capacity uncertainty" OR "processing capacity" OR "mill capacity")` |
| P3 coupure+arrêts | 6 | `("cut-off grade" OR "cutoff grade" OR "cut-off grades" OR "cutoff grades" OR "break-even grade") AND (interruption OR interruptions OR disruption OR disruptions OR stoppage OR stoppages OR downtime OR outage OR outages)` |
| P4 minerai devient stérile | 5 | `(ore OR orebody) AND ("becomes waste" OR "reclassified as waste" OR "ore sterilization" OR "ore sterilisation" OR "resource sterilization" OR "resource sterilisation") AND (economic OR energy OR cost)` |
| P5 planification+courant | 118 | `("mine planning" OR "mine scheduling" OR "production scheduling" OR "open pit") AND ("load shedding" OR "power outage" OR "power outages" OR "power availability" OR "energy availability" OR "intermittent power" OR "renewable energy") AND (mine OR mining)` |
| P6 réserves+énergie | 15 | `("ore reserves" OR "mineral reserves" OR "copper reserves") AND ("energy price" OR "energy cost" OR "energy costs" OR "electricity price" OR "electricity cost")` |
| P7 français | 0 | `("teneur de coupure") AND (électricité OR énergie OR courant)` |
| P8 chine/espagnol | 0 | `("ley de corte") AND (energía OR electricidad)` |
| P9 or+délestage | 6 | `(gold OR platinum OR copper OR mine) AND (loadshedding OR "load-shedding" OR "load shedding" OR "electricity crisis") AND (reserves OR "pay limit" OR "marginal ore" OR "low-grade ore" OR "grade")` |
| R1 maintenance pendant coupures | 72 | `("opportunistic maintenance" OR "maintenance scheduling") AND ("load shedding" OR "power outage" OR "power outages" OR "power interruptions")` |
| R2 idem mines | 20 | `(mine OR mines OR mining OR concentrator OR "mineral processing") AND maintenance AND ("load shedding" OR loadshedding OR "power outages") AND (schedule OR scheduling OR planning)` |
| R3 prévoir coupures | 17 | `("load shedding" OR "power outages") AND (forecasting OR prediction) AND ("machine learning") AND ("South Africa" OR Eskom OR Africa)` |
| R4 prévoir pour mines | 84 | `(mine OR mines OR mining OR concentrator OR "mineral processing") AND ("load shedding" OR "power outage" OR "power outages") AND (forecasting OR prediction OR predict)` |
| R5 seuil + diesel | 7 | `("cut-off grade" OR "cutoff grade") AND (diesel OR generator OR generators OR solar OR photovoltaic OR microgrid)` |
| R6 seuil + fiabilité | 32 | `("cut-off grade" OR "cutoff grade") AND (reliability OR availability) AND (plant OR mill OR concentrator OR power)` |

### Recherche complémentaire, après relecture critique

OpenAlex, titre et résumé. Aucun résultat ne relie les coupures à la teneur de coupure. Ce n'est pas une
revue systématique : Scopus et Web of Science n'ont pas été consultés.

| Requête | Résultats |
|---|---|
| `"cut-off grade" "load shedding"` | 1 |
| `"cut-off grade" "power outage"` | 0 |
| `"cutoff grade" electricity supply interruption` | 0 |
| `"cut-off grade" "power supply" capacity mine` | 0 |
| `"cut-off grade" "energy availability"` | 0 |
| `"cut-off grade" downtime plant availability` | 0 |
| `"load curtailment" mine maintenance scheduling` | 0 |
| `"load shedding" forecast maintenance window` | 1 |
| `"load shedding" schedule prediction machine learning area` | 1 |
| `"power outage" forecast mining plant` | 2 |
| `copper mine "power outages" production Congo Zambia` | 0 |
| `"load shedding" copper mine Zambia production` | 1 |
| `"load shedding" concentrator milling mineral processing` | 0 |
| `"stockpile" "cut-off grade" Lane opportunity cost review` | 0 |
| `ore reserves electricity reliability mine` | 2 |
