# Kuprea

**How much copper does a mine lose because the power goes out?**

*[Version française](README.fr.md)*

Kuprea is an independent research project by Yannick Magayane. It applies data science to mining
and energy: it measures how grid outages, diesel generators and solar panels change a copper mine's
output, its costs, and the rock it can afford to process.

The name comes from the Latin *cupreus*, "made of copper".

> **What is real and what is not.** The main dataset is synthetic: its mines, prices, outages and
> equipment are simulated. A second notebook tests the ideas on a real copper deposit and on real
> load-shedding schedules. No real mine has been analysed yet.

## The problem in plain words

A mine only processes rock that contains enough copper to pay for its own processing. That limit is
called the **cut-off grade**. Rock below it is treated as waste.

When the grid fails, three things happen:

1. **Output drops**, during the outage and while the plant restarts.
2. **Energy costs rise**, because diesel power is more expensive than grid power.
3. **The cut-off grade rises**, so rock that was worth processing becomes waste.

Kuprea calls that last part **ghost ore**: copper lost because of electricity, not geology.

## Main results

| Question | Result on the synthetic mines |
|---|---|
| How much capacity is lost? | 4.0%, 8.2% and 18.0% for the three mines |
| Is the loss over when power returns? | No. Restarting adds 0.6 to 2.6 points of lost capacity |
| Is diesel backup worth running? | Yes: about $1,070M of margin kept for $262M of extra energy cost, excluding equipment |
| Is diesel worth it for poor rock? | No. At $0.80/kWh, the cut-off grade rises from 0.44% to 0.74% copper |
| Is ghost ore large? | No, not here: about 0.01% of the profitable copper |
| When could it matter? | With very variable grades, above 1% once 14% of capacity is lost |

The last four rows depend on assumed costs, including a 35% fixed-cost share.
The starting hypothesis, that ghost ore would be large, was **not** confirmed for rich, uniform ore.

## Tests on real data

**A real copper deposit** (KD, Arizona, 14,153 blocks). Ghost ore is negligible when the cut-off
grade is 0.3% or 0.4%. It reaches 4.8% of the profitable copper with a 0.6% cut-off and 20% of
capacity lost, assuming 35% fixed costs.

**Losses published in the DRC.** Three operations published usable figures. Each one measures its loss
in its own way, so they cannot be ranked.

| Operation | Published figure | Share of capacity |
|---|---|---|
| Kamoa-Kakula, Jan.–Sept. 2024 | about 36,000 t of copper lost | 10.6% |
| Kamoto Copper Company (KCC), 2012 / 2013 / 2014 | 1,609 / 1,926 / 928 hours lost | 18.3% / 22.0% / 10.6% |
| Kinsevere, 2025 | target cut by about 14,000 t | 21.0% |

Applied to the KD deposit, these losses turn 2.1% to 5.8% of the profitable copper into ghost ore with a
0.6% cut-off, assuming 35% fixed costs. The result is very sensitive: changing only the copper price by ±20%
moves the central case from 8% to between 3% and 26%. Sources are in the article.

**Predicting outages** (South Africa, October 2023 to March 2024). Every day at 6 p.m., the method picks
tomorrow's best 2-hour maintenance window, so that the stop falls during an outage.

| Method | Outage hours covered per day |
|---|---|
| Same as yesterday | 0.24 |
| Hourly frequency over the last 60 days | 0.26 |
| Gradient boosting, on utilities it has never seen | 0.60 |
| Same day of the month, last 12 months | 0.63 |
| Gradient boosting, with local history | 0.73 |
| Best cycle of each area, fixed before the test | 0.97 |
| **Kuprea adaptive method** | **0.97** |
| Best possible | 1.13 |

The adaptive method follows 31 repetition rules and uses the one that worked best recently in each area.
It needs about three months of local outage history, but no data from other utilities. A fixed, well-chosen cycle does equally
well: the benefit comes from finding the right rhythm, not from adapting. The method cannot predict outages
that follow no rhythm, and it failed to beat the monthly rule clearly on the 11 outage days after the test.

## Dashboard and article

- **Interactive dashboard**, in English and French: download `notebooks/tableau_de_bord.html` and open it
  in a browser.
- **Article** (preprint, not peer reviewed): [English](article/kuprea_en.pdf), [French](article/kuprea_fr.pdf).
  To rebuild it: `uv run scripts/article.py --pdf` (requires LaTeX).

![Kuprea dashboard](article/figures/dashboard_en.png)

## Analyse your own mine

1. Fill in `donnees/modele_import/modele_kuprea.xlsx`: one row per mine and per day, plus your costs.
2. Save it in `donnees/entreprise/`. Git ignores this folder, and nothing is sent online.
3. Run:

```bash
uv run scripts/analyser_mine.py donnees/entreprise/my_mine.xlsx
```

The program lists the rows to fix, then writes an Excel report with lost tonnes, lost capacity, extra
energy cost and the corrected cut-off grade. It needs at least 60 days, including 15 with an outage,
and refuses to conclude otherwise.

## Quick start

You need Python 3.13 or later and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/YannickMagayane/kurpea.git
cd kurpea
uv sync                                # install dependencies
uv run scripts/generer_donnees.py      # build the dataset
uv run pytest                          # run the tests
uv run scripts/telecharger_reel.py     # download the real data (notebook 2 only)
uv run --with jupyterlab jupyter lab notebooks/
```

Building the dataset creates 33.7 million rows. It takes 1.5 to 3 minutes and about 2.1 GB of
memory. For a small version, add `--echelle 0.05 --sortie /tmp/kuprea`. Use `--graine` to change
the random seed (default: 42).

To read the results without installing anything, download
the `.html` files in `notebooks/` and open them in a browser.

The code, notebook and workbook are written in French.

## What is in the repository

| Path | Content |
|---|---|
| `notebooks/01_minerai_fantome.ipynb` | Full analysis, with method, originality and limitations |
| `notebooks/02_donnees_reelles.ipynb` | Tests on a real deposit and real outage schedules |
| `notebooks/03_tableau_de_bord.ipynb` | Checks the results and shows the dashboard |
| `article/` | Article in English and French: LaTeX source, figures, bibliography |
| `resultats/` | Aggregated results exported by notebooks 1 and 2 |
| `scripts/article.py` | Builds the figures, numbers and PDFs of the article |
| `scripts/tableau_de_bord.py` | Builds the dashboard |
| `scripts/analyser_mine.py` | Analyses a mining company's file |
| `scripts/prevision_coupures.py` | Outage prediction model |
| `scripts/telecharger_reel.py` | Downloads the real data |
| `scripts/generer_donnees.py` | Simulates the mines and builds the DuckDB database |
| `scripts/minerai_fantome.py` | Cut-off grade and ghost ore formulas |
| `scripts/classeur_excel.py` | Builds the Excel workbooks |
| `donnees/apercu_kuprea.xlsx` | Dashboard, yearly summary and an editable cut-off simulator |
| `donnees/modele_import/` | Template showing the data a mining company would provide |
| `docs/revue/` | Literature search: queries and references |
| `tests/` | Automated tests |

## The dataset

It covers 1 January 2006 to 15 December 2026. The three mines open in 2008, 2012 and 2017.

| Table | Content | Rows |
|---|---|---|
| `usine_minute` | Processing plant, one row per minute, with energy sources | 23,073,120 |
| `camions` | Truck trips | 6,313,374 |
| `carottes` | Drill core assays | 2,428,755 |
| `echantillons_sol` | Soil samples | 1,677,588 |
| `zones`, `resume_zone` | 200 m land cells and their summary | 62,500 each |
| `forages` | Drill holes | 20,966 |
| `pannes` | Equipment failures | 17,621 |
| `production_jour` | Daily summary per mine | 16,023 |
| `decisions` | Discovery or abandonment of a cell | 12,148 |
| `marche_mensuel` | Monthly prices and costs | 252 |
| `secours_electrique` | Installed generators and solar panels | 4 |

## Method

When the plant is the bottleneck, the cut-off grade is:

$$g = \frac{c\left(1-\varphi+\dfrac{\varphi}{A}\right)+e}{P\,r}$$

where $c$ is the cost per tonne of ore, $\varphi$ the share of fixed costs, $A$ the available
capacity, $e$ the extra energy cost per tonne, $P$ the copper price and $r$ the recovery rate.

1. Align every outage on the moment power returns and measure the recovery of the plant.
2. Split lost capacity into outage, restart and poorly recovered copper.
3. Compute the cut-off grade with and without outages.
4. Count the rock that falls between the two.
5. Repeat for several fixed-cost shares and types of deposit.

## Is it original?

To the best of our knowledge, no published work directly links power outages, diesel or solar
backup, and the cut-off grade. This is not proof: only abstracts were read, and patents and internal
company reports were not searched. The link between plant capacity and cut-off grade is already
known (Lane's theory). Related work is listed in the notebook.

## Limitations

- Restart time and backup equipment are assumptions built into the simulator. Finding them again
  checks the method, not reality.
- The diesel price comes from a single 2026 source; grid and solar prices are assumptions.
- The fixed-cost term only applies when the plant limits production.
- Equipment purchase, cobalt revenue and the time value of money are not included.
- The South African outages are scheduled, not observed. A mine with a published schedule should use
  that schedule rather than a prediction.
- In the KD file, grades below 0.3% appear to have been removed.

**Next step:** analyse data from a real mine.

## Licence

[Apache 2.0](LICENSE). The code is free to use, including commercially.

The real data is not included and keeps its own terms: KD from [MineLib](https://minelib.org) is for
academic use, and the [load-shedding data](https://huggingface.co/datasets/beyarkay/south-africa-loadshedding)
is CC BY-NC-SA 4.0, so **non-commercial**. A commercial use must rely on the client's own data.
