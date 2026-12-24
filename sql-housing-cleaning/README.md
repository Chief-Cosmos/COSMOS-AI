# SQL data cleaning — housing data

A SQL-first cleaning and profiling project on a 5,000-row housing dataset. The source packs
street, city, state and ZIP+4 into a single `Address` field separated by line breaks — the
project parses it into typed columns, validates every row, scans for outliers and produces a
repeatable quality report.

> The CSV is a widely circulated public teaching dataset for regression tutorials
> (5,000 rows, 7 columns). Treat it as illustrative, not as real market evidence.

## Files

```
sql-housing-cleaning/
├── README.md
├── data/housing.csv              5,000 rows × 7 columns
├── sql/
│   ├── 01_schema.sql             raw_housing landing table
│   ├── 02_clean.sql              stg_housing + clean_housing views (address parsing)
│   ├── 03_quality_checks.sql     profile, duplicates, ranges, address parsing, IQR outliers
│   └── 04_analysis.sql           descriptive headline KPIs and breakdowns
├── run_sql.py                    loads CSV, runs everything in SQLite, writes outputs/
├── requirements.txt              pandas
└── outputs/
    ├── cleaning_report.md        generated report with every query result
    └── *.csv                     one CSV per named query
```

## Source columns

`Avg. Area Income`, `Avg. Area House Age`, `Avg. Area Number of Rooms`,
`Avg. Area Number of Bedrooms`, `Area Population`, `Price`, `Address`.

`Address` has the shape `Street\nCity, ST 12345` or `Street\nCity, ST 12345-6789`
(plus APO/FPO/DPO military addresses such as `USNS Brown\nFPO AP 85833`).

## What the SQL does

1. **`01_schema.sql`** — `raw_housing` with a `row_id` primary key and untyped input columns.
2. **`02_clean.sql`**
   - `stg_housing`: trims text, rounds numerics, removes blank addresses and exact duplicates.
   - `clean_housing`: CTEs split `Address` on `CHAR(10)` into `street` and `city_state_zip`,
     extract the 5-digit or ZIP+4 `postal_code`, take the last two characters as `state_code`
     and strip the trailing comma for `city`; adds `price_per_room`,
     `price_to_income_ratio` and `is_valid_row` (positive numerics, 2-letter state code and
     numeric postal code).
3. **`03_quality_checks.sql`** — `profile_raw`, `duplicate_check`, `range_checks`,
   `address_parsing` and `outlier_scan` (quartiles via `PERCENT_RANK()` and 1.5 × IQR
   fences; outliers are flagged, never deleted).
4. **`04_analysis.sql`** — `headline_kpis`, `price_by_state_top10`, `price_by_bedrooms`,
   `income_quartile_price` (`NTILE(4)` over area income) and `highest_price_rows`.

Runs on **SQLite 3.42** (in-memory) via `run_sql.py`; SQL is standard enough to port to
PostgreSQL/SQL Server (swap `INSTR`/`SUBSTR`/`GLOB` for `STRPOS`/`SUBSTRING`/regex or
`CHARINDEX`/`PATINDEX`).

## Results (from `outputs/cleaning_report.md`)

**Data quality**

| Check | Result |
|---|---|
| Raw rows / distinct addresses | 5,000 / 5,000 |
| Blank addresses, null income or price | 0 |
| Exact duplicates / non-positive numerics | 0 / 0 |
| Rows parsed to valid street, city, state, postal code | **5,000 (100%)** |
| Distinct state/territory codes | 62 |
| Outliers by 1.5 × IQR — Price | 35 (0.70%) |
| — Avg. Area Income | 32 (0.64%) |
| — Area Population | 30 (0.60%) |
| — Avg. Area House Age | 25 (0.50%) |
| — Avg. Area Number of Rooms | 24 (0.48%) |
| — Avg. Area Number of Bedrooms | 0 (0.00%) |

**Headline figures:** average price 1,232,073; average area income 68,583; average house age
5.98 years; average 6.99 rooms / 3.98 bedrooms; average price per room 177,647.

**Income quartile vs average price**

| Area income quartile | Income range | Avg price | Avg house age |
|---|---|---:|---:|
| Q1 | 17,797 – 61,479 | 945,678 | 5.98 |
| Q2 | 61,481 – 68,804 | 1,163,242 | 5.99 |
| Q3 | 68,805 – 75,782 | 1,298,843 | 5.96 |
| Q4 | 75,786 – 107,702 | 1,520,527 | 5.98 |

**Price by bedroom count:** 2 → 1,128,531 (n=828); 3 → 1,220,989 (n=1,508);
4 → 1,217,147 (n=1,450); 5 → 1,337,119 (n=602); 6 → 1,331,503 (n=612).

**Highest average price by state** (states with ≥25 homes): AK 1,337,328 (n=67),
TX 1,336,076 (n=78), UT 1,308,736 (n=77), CO 1,299,452 (n=75), SD 1,272,387 (n=80).
Highest single row: 2,469,066 (FPO, AE, 9.7 rooms, 7.7 years old).

## Interpretation notes

- The income quartile gradient (945,678 → 1,520,527) is descriptive. Area income, house age,
  rooms and bedrooms move together; this is not a causal estimate.
- State comparisons are unadjusted — average income and house age differ by state and were
  not controlled.
- 100% of rows pass validation by design: the dataset is unusually clean apart from the
  packed `Address` field and statistical outliers. The value of the pipeline is the parsed,
  typed output and the documented checks, not dramatic cleaning counts.
- APO/FPO/DPO addresses legitimately parse with `state_code` `AA`/`AE`/`AP` and city
  `APO`/`FPO`/`DPO`; they are valid rows, not errors.
- Outliers are statistical (IQR), not necessarily data-entry errors, so they are flagged
  rather than removed.

## Run

```bash
pip install -r requirements.txt      # pandas
python run_sql.py
```

Needs Python 3.9+ (uses `sqlite3` from the standard library). Every query writes a CSV and
`outputs/cleaning_report.md` is regenerated from the live database.
