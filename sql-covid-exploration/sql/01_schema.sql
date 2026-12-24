-- 01_schema.sql — raw landing table for the ECDC COVID-19 snapshot.

DROP VIEW IF EXISTS clean_covid;
DROP TABLE IF EXISTS raw_covid;

CREATE TABLE raw_covid (
    date_rep        TEXT,     -- dd/mm/yyyy
    day             INTEGER,
    month           INTEGER,
    year            INTEGER,
    cases           INTEGER,
    deaths          INTEGER,
    country         TEXT,
    geo_id          TEXT,
    country_code    TEXT,
    population      REAL,
    continent       TEXT
);
