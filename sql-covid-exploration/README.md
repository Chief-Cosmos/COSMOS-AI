# SQL data exploration — COVID-19 data (ECDC snapshot to 1 July 2020)

An exploratory SQL project on the public ECDC COVID-19 country/territory dataset: coverage
profiling, global and continental aggregates, per-capita comparisons, crude case-fatality
ratios, top countries, a monthly time series and a 7-row rolling window for Nigeria.

> Public health surveillance data, snapshot ending **1 July 2020**. Crude case-fatality
> ratios reflect testing and reporting differences, not medical risk; this is a data-skills
> demonstration, not an epidemiological analysis.

## Files

```
sql-covid-exploration/
├── README.md
├── data/covid19_ecdc.csv          26,982 rows × 11 columns
├── sql/
│   ├── 01_schema.sql              raw_covid landing table
│   ├── 02_clean.sql               clean_covid view (typed dates, tidy labels, population)
│   └── 03_exploration.sql         10 named exploratory queries
├── run_sql.py                     loads CSV, runs queries in SQLite, writes outputs/
├── requirements.txt               pandas
└── outputs/
    ├── exploration_report.md      generated report
    └── *.csv                      one CSV per named query
```

## Source columns

`dateRep` (dd/mm/yyyy), `day`, `month`, `year`, `cases`, `deaths`,
`countriesAndTerritories`, `geoId`, `countryterritoryCode`, `popData2019`, `continentExp`.

## What the SQL does

- **`01_schema.sql`** — `raw_covid` landing table.
- **`02_clean.sql`** — `clean_covid` view: builds ISO `date_iso` from `dd/mm/yyyy`, casts
  types, replaces underscores in country/continent labels (`Cote_dIvoire` → `Cote dIvoire`),
  maps blank `geoId` to null and treats non-positive population as null. No rows are
  dropped; negatives are surfaced by the coverage query.
- **`03_exploration.sql`** — named `-- @query` blocks run in order:
  `data_coverage`, `global_totals`, `continent_summary`, `africa_top10`,
  `top10_countries_by_cases`, `monthly_global`, `cfr_large_outbreaks`,
  `nigeria_daily_rolling`, `extreme_daily_cases`. (10 blocks; the last is listed in the
  report.)

## Coverage and data-quality profile (`data_coverage`)

| Metric | Value |
|---|---:|
| Rows | 26,982 |
| Countries/territories | 210 |
| Date range | 2019-12-31 → 2020-07-01 |
| Distinct dates | 184 |
| Rows with no 2019 population | 64 |
| Rows with negative cases | 15 |
| Rows with negative deaths | 2 |
| Total cases (sum as reported) | 10,446,353 |
| Total deaths (sum as reported) | 511,037 |
| Crude CFR | 4.89% |

Negative rows are daily downward corrections (15 for cases, 2 for deaths) and are retained,
not deleted; the 64 rows without population fall under the single `Other` continent group
(cases 696, deaths 7) and are excluded from per-100k rates by `NULL` population.

## Results (from `outputs/exploration_report.md`)

**Continental summary**

| Continent | Countries/territories | Cases | Deaths | Crude CFR | Cases per 100k | Deaths per 100k |
|---|---:|---:|---:|---:|---:|---:|
| America | 49 | 5,327,057 | 252,485 | 4.74% | 525.6 | 24.9 |
| Europe | 54 | 2,442,700 | 191,962 | 7.86% | 318.8 | 25.1 |
| Asia | 43 | 2,261,403 | 56,303 | 2.49% | 49.8 | 1.2 |
| Africa | 55 | 405,076 | 10,147 | 2.50% | 31.0 | 0.8 |
| Oceania | 8 | 9,421 | 133 | 1.41% | 23.3 | 0.3 |
| Other | 1 | 696 | 7 | 1.01% | — | — |

**Top 10 countries by reported cases:** United States of America 2,634,432 (deaths 127,410; CFR 4.84%),
Brazil 1,402,041 (59,594; 4.25%), Russia 647,849 (9,320; 1.44%), India 585,493 (17,400;
2.97%), United Kingdom 312,654 (43,730; 13.99%), Peru 285,213 (9,677; 3.39%),
Chile 279,393 (5,688; 2.04%), Spain 249,271 (28,355; 11.38%), Italy 240,578 (34,767;
14.45%), Iran 227,662 (10,817; 4.75%).

**Africa — top 10 by reported cases:** South Africa 151,209 (2,657 deaths; 1.76%),
Egypt 68,311 (2,953; 4.32%), Nigeria 25,694 (590; 2.30%), Ghana 17,741 (112; 0.63%),
Algeria 13,907 (912; 6.56%), Cameroon 12,592 (313; 2.49%), Morocco 12,533 (228; 1.82%),
Cote dIvoire 9,499 (68; 0.72%), Sudan 9,258 (572; 6.18%),
Democratic Republic of the Congo 7,038 (169; 2.40%).

**Monthly global totals** (2019-12-31 → 2020-07-01)

| Month | Cases | Deaths | Crude CFR |
|---|---:|---:|---:|
| 2019-12 | 27 | 0 | 0.00% |
| 2020-01 | 9,799 | 213 | 2.17% |
| 2020-02 | 75,397 | 2,708 | 3.59% |
| 2020-03 | 714,451 | 35,784 | 5.01% |
| 2020-04 | 2,335,452 | 189,116 | 8.10% |
| 2020-05 | 2,893,612 | 141,172 | 4.88% |
| 2020-06 | 4,244,686 | 136,316 | 3.21% |
| 2020-07 (1 day) | 172,929 | 5,728 | 3.31% |

**Crude CFR among countries with ≥10,000 cases** (top by ratio): France 18.11%,
Belgium 15.86%, Italy 14.45%, United Kingdom 13.99%, Mexico 12.28%, Netherlands 12.16%,
Spain 11.38%, Canada 8.25%, Ecuador 8.02%, Sweden 7.79%.

**Nigeria 7-row rolling window** (latest rows; rows are reporting days in the snapshot):
1 Jul 2020: 561 cases, 7-row sum 4,323, average 617.6, 17 deaths; 30 Jun: 566 / 4,214 /
602.0 / 8; 29 Jun: 490 / 4,323 / 617.6 / 7; 28 Jun: 779 / 4,269 / 609.9 / 4.
The window sums and averages the current row plus the six preceding rows ordered by
`date_iso` (`ROWS BETWEEN 6 PRECEDING AND CURRENT ROW`), so it is trailing, not centred.

**Largest single-day case counts in the snapshot:** Brazil 20 Jun (54,771), USA 26 Apr
(48,529), Brazil 27 Jun (46,860), USA 27 Jun (45,527), USA 1 Jul (43,880).

## Interpretation cautions

- **Crude CFR = deaths ÷ cases** is not comparable across countries or months: testing
  capacity, case definitions, reporting lags and population age structure all shift it.
  CFR differences in `cfr_large_outbreaks` say more about reporting than about the virus.
- Cases per 100k divides total reported cases by the **2019** population column; it is a
  crude rate, not an infection rate, and coverage varies (64 rows lack population).
- The snapshot ends 1 July 2020, so July is a single day and the June totals are incomplete
  relative to full months of reporting; continent and country totals are cumulative sums of
  reported daily values, not a fresh snapshot reconciliation.
- Negative daily values (15 cases, 2 deaths) are retained as reported corrections; they can
  make small-area or single-day rates look odd.

## Run

```bash
pip install -r requirements.txt      # pandas
python run_sql.py
```

Needs Python 3.9+ (uses `sqlite3` from the standard library). Every `-- @query` block writes
a CSV and `outputs/exploration_report.md` is regenerated.
