# Kuprea

**How much copper does a mine lose because the power goes out?**

*[Version française](README.fr.md)*

Kuprea is an independent research project by Yannick Magayane. It applies data science to mining
and energy: it measures how grid outages, diesel generators and solar panels change a copper mine's
output, its costs, and the rock it can afford to process.

The name comes from the Latin *cupreus*, "made of copper".

> **Synthetic data.** The mines, prices, outages and equipment are simulated. They do not describe
> any real place or company. The results test a method; they are not evidence about a real mine.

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
| Should all rock be processed on diesel? | No. At $0.80/kWh, the cut-off grade rises from 0.44% to 0.73% copper |
| Is ghost ore large? | No, not here: about 0.01% of the profitable copper |
| When could it matter? | With very variable grades, above 1% once 14% of capacity is lost |

The last four rows depend on assumed costs, including a 35% fixed-cost share.
The starting hypothesis, that ghost ore would be large, was **not** confirmed for rich, uniform ore.

## Quick start

You need Python 3.13 or later and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/YannickMagayane/kurpea.git
cd kurpea
uv sync                                # install dependencies
uv run scripts/generer_donnees.py      # build the dataset
uv run pytest                          # run the tests
uv run --with jupyterlab jupyter lab notebooks/01_minerai_fantome.ipynb
```

Building the dataset creates 33.7 million rows. It takes 1.5 to 3 minutes and about 2.1 GB of
memory. For a small version, add `--echelle 0.05 --sortie /tmp/kuprea`. Use `--graine` to change
the random seed (default: 42).

To read the results without installing anything, download
`notebooks/01_minerai_fantome.html` and open it in a browser.

The code, notebook and workbook are written in French.

## What is in the repository

| Path | Content |
|---|---|
| `notebooks/01_minerai_fantome.ipynb` | Full analysis, with method, originality and limitations |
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
- Reading a company's completed template automatically is not implemented yet.

**Next step:** test the method on real data.

## Licence

[Apache 2.0](LICENSE). Free to use, including commercially.
