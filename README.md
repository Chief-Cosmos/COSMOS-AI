# Data analytics portfolio

**SQL · Power BI · Python — evidence-first analytics for supply-chain and operations problems, building into applied machine learning.**

I work where operations meet data and machine learning: cleaning messy records, testing whether separate datasets can actually be linked, building reporting that says what it can and cannot prove, and developing predictive models for supply-chain and operations decisions. Every project here ships with the data, the cleaning logic, the model or SQL, the numbers and the limitations.

**Currently building — applied machine learning:** I am currently taking Machine Learning and Data Science training at The Incubator Hub and specialising further, with hands-on practice in Python, pandas, scikit-learn, feature engineering and model evaluation applied to supply-chain and operations datasets. The projects published here currently cover SQL and synthetic Power BI; ML projects will be added only with reproducible code, data provenance and documented limits.

> **Synthetic-data notice.** All three Power BI projects in this repository use
> **synthetic data** generated for demonstration (see each project README for its seed and
> assumptions). They show techniques and reporting design; they are **not** real company,
> supplier, container, shipment, customs or financial records. The SQL projects use public
> datasets (a housing teaching dataset and an ECDC COVID-19 snapshot).

## Start here

| Project | Question | Tools | Signature result |
|---|---|---|---|
| [SQL housing cleaning](sql-housing-cleaning/) | Can a packed address field be split into typed, validated columns without losing rows? | SQL (SQLite) | 5,000 rows parsed to street, city, state and postal code (100%); 62 state codes; outliers flagged via 1.5 × IQR, not deleted |
| [SQL COVID-19 exploration](sql-covid-exploration/) | What can 26,982 rows of surveillance data honestly say about the first six months of the pandemic? | SQL (SQLite) | Coverage audit, continent/country summaries, crude CFR, monthly series, 7-row rolling window for Nigeria — with reporting caveats |
| [Cold-chain excursion monitoring](powerbi-projects/cold-chain-excursion-monitoring/) | Which lanes and sensors breach temperature bands, and how trustworthy is the logger evidence? | Power Query, star & 3NF models, DAX | 1,920 clean readings from 1,928 raw; 3.83% of valid readings in excursion; Port Harcourt–Enugu 7.7% (confounded with sensor S-03) |
| [Container deposit & refund reconciliation](powerbi-projects/container-deposit-refund-recovery/) | How much of NGN 333.0m in container deposits was recovered, and what cannot be reconciled? | Power Query, two-fact galaxy schema, DAX | 59.9% period recovery rate; NGN 26.9m control variance (13.1% of refunds); NGN 73.5m aged >60 days |
| [Trade documentation milestone control](powerbi-projects/trade-documentation-milestone-control/) | Where do import documentation milestones slip, and what is the cycle time? | Power Query, role-playing dates, DAX | 59.4% on-time completion; 21.9-day average cycle time; bottleneck at *Container delivered* (52.6% on time) |

## Power BI dashboard previews (synthetic)

The three PNGs below are **Python/matplotlib-rendered previews** of the semantic models and
KPI measures — the Power BI Desktop files are not committed and these are not `.pbix`
screenshots. The intended Power BI layout mirrors the same cards and charts.

| Cold-chain excursion monitoring | Container deposit & refund recovery |
|---|---|
| ![Cold-chain dashboard preview](powerbi-projects/cold-chain-excursion-monitoring/dashboard/dashboard_preview.png) | ![Container refund dashboard preview](powerbi-projects/container-deposit-refund-recovery/dashboard/dashboard_preview.png) |

**Trade documentation milestone control**

![Trade documentation dashboard preview](powerbi-projects/trade-documentation-milestone-control/dashboard/dashboard_preview.png)

Each Power BI project also contains:

- `data/` — raw synthetic CSVs with deliberately injected dirt, plus dimension tables
- `powerquery/*.pq` — Power Query (M) scripts mirroring the cleaning pipeline
- `dax/measures.dax` — measure definitions with exact KPI logic
- `diagrams/star_schema.png` and `diagrams/normal_schema.png` — reporting model and operational 3NF source
- `model/DATA_MODEL.md` — grain, keys, relationships, flag definitions, conventions and limitations
- `outputs/` — cleaned data, KPI JSON/CSV and the generated report

## What this repository demonstrates

| Capability | Where to look |
|---|---|
| SQL cleaning, string parsing, validation, quartiles and window functions | [`sql-housing-cleaning/sql/`](sql-housing-cleaning/sql/), [`sql-covid-exploration/sql/`](sql-covid-exploration/sql/) |
| Power Query (M): typing, deduplication, error handling, joins, derived flags | [`powerbi-projects/*/powerquery/`](powerbi-projects/) |
| Dimensional modelling: star schema, galaxy schema, normalised source, role-playing dates, `USERELATIONSHIP` | [`cold-chain model`](powerbi-projects/cold-chain-excursion-monitoring/model/DATA_MODEL.md), [`container model`](powerbi-projects/container-deposit-refund-recovery/model/DATA_MODEL.md), [`trade model`](powerbi-projects/trade-documentation-milestone-control/model/DATA_MODEL.md) |
| DAX: conditional measures, ratios, `SUMX`, `FILTER`, `DATEDIFF`, `USERELATIONSHIP` | [`powerbi-projects/*/dax/measures.dax`](powerbi-projects/) |
| Semantic definitions and metric caveats (period ratio vs cohort rate, reading-weighted vs shipment-weighted) | Each project README and data dictionary |
| Reproducible analysis: seeded generators, build scripts, expected outputs | [`powerbi-projects/scripts/`](powerbi-projects/scripts/) and `run_sql.py` in each SQL project |

## Repository layout

```
.
├── README.md
├── LICENSE
├── sql-housing-cleaning/
│   ├── data/housing.csv
│   ├── sql/01_schema.sql → 04_analysis.sql
│   ├── run_sql.py
│   └── outputs/
├── sql-covid-exploration/
│   ├── data/covid19_ecdc.csv
│   ├── sql/01_schema.sql → 03_exploration.sql
│   ├── run_sql.py
│   └── outputs/
└── powerbi-projects/
    ├── scripts/                        generators, build scripts, shared chart helpers
    ├── cold-chain-excursion-monitoring/
    ├── container-deposit-refund-recovery/
    └── trade-documentation-milestone-control/
```

## Run it yourself

Requires **Python 3.9+**. The SQL projects need only `pandas` (plus the standard-library
`sqlite3`); the Power BI generators need `numpy`, `pandas` and `matplotlib`.

```bash
pip install pandas numpy matplotlib

# SQL projects — each rebuilds its outputs/ and Markdown report
python sql-housing-cleaning/run_sql.py
python sql-covid-exploration/run_sql.py

# Power BI projects — regenerate synthetic data, then rebuild outputs and previews
python powerbi-projects/scripts/gen_cold_chain.py
python powerbi-projects/scripts/build_cold_chain.py

python powerbi-projects/scripts/gen_container_refunds.py
python powerbi-projects/scripts/build_container_refunds.py

python powerbi-projects/scripts/gen_trade_milestones.py
python powerbi-projects/scripts/build_trade_milestones.py
```

All scripts resolve paths from their own location, so they can be launched from any working
directory. Each project README also lists the steps to rebuild the model in Power BI
Desktop from the `.pq` and `.dax` files.

## Data provenance and limits

- **Housing dataset** — a widely circulated public teaching dataset (5,000 rows × 7 columns);
  useful for demonstrating parsing and quality checks, not market evidence.
- **COVID-19 dataset** — public ECDC country/territory snapshot ending 1 July 2020. Crude
  case-fatality ratios and per-capita rates are descriptive only and are sensitive to testing,
  reporting lags and population coverage.
- **Power BI projects** — fully synthetic, generated with fixed seeds (42, 7, 21). Organisations,
  customers, carriers, containers, files, sensors and amounts are invented. Dirt is injected on
  purpose so the cleaning steps have something real to do.

What you will **not** find here: personal contact details, employer or client records, real
container/shipment/supplier registers, or real bank or payment data.

## Licence

Code and write-ups are released under the MIT Licence (see [`LICENSE`](LICENSE)). The public
datasets remain subject to their original terms. The site theme used elsewhere is not part of
this repository.
