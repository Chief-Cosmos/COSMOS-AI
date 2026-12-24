-- 02_clean.sql — typed, readable view over the raw snapshot.
-- Keeps every source row; quality problems are surfaced by 03_exploration.sql.

DROP VIEW IF EXISTS clean_covid;
CREATE VIEW clean_covid AS
SELECT
    date_rep,
    SUBSTR(date_rep, 7, 4) || '-' || SUBSTR(date_rep, 4, 2) || '-' || SUBSTR(date_rep, 1, 2) AS date_iso,
    CAST(day AS INTEGER)   AS day,
    CAST(month AS INTEGER) AS month,
    CAST(year AS INTEGER)  AS year,
    CAST(cases AS INTEGER) AS cases,
    CAST(deaths AS INTEGER) AS deaths,
    REPLACE(TRIM(country), '_', ' ') AS country,
    NULLIF(TRIM(geo_id), '') AS geo_id,
    NULLIF(TRIM(country_code), '') AS country_code,
    CASE WHEN population IS NULL OR population <= 0 THEN NULL ELSE population END AS population,
    REPLACE(TRIM(continent), '_', ' ') AS continent
FROM raw_covid;
