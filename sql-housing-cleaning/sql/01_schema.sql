-- 01_schema.sql — raw landing table for the housing dataset.
-- The CSV is loaded into raw_housing by run_sql.py.

DROP VIEW IF EXISTS clean_housing;
DROP VIEW IF EXISTS stg_housing;
DROP TABLE IF EXISTS raw_housing;

CREATE TABLE raw_housing (
    row_id                     INTEGER PRIMARY KEY,
    avg_area_income            REAL,
    avg_area_house_age         REAL,
    avg_area_number_of_rooms   REAL,
    avg_area_number_of_bedrooms REAL,
    area_population            REAL,
    price                      REAL,
    address                    TEXT
);
