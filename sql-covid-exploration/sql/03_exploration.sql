-- 03_exploration.sql — exploratory queries used in the report.

-- @query data_coverage
SELECT
    COUNT(*)                                   AS rows,
    COUNT(DISTINCT country)                    AS countries_and_territories,
    MIN(date_iso)                              AS first_date,
    MAX(date_iso)                              AS last_date,
    COUNT(DISTINCT date_iso)                   AS distinct_dates,
    SUM(CASE WHEN population IS NULL THEN 1 ELSE 0 END) AS rows_without_population,
    SUM(CASE WHEN cases < 0 THEN 1 ELSE 0 END)  AS rows_with_negative_cases,
    SUM(CASE WHEN deaths < 0 THEN 1 ELSE 0 END) AS rows_with_negative_deaths,
    SUM(cases)                                 AS total_cases,
    SUM(deaths)                                AS total_deaths
FROM clean_covid;

-- @query global_totals
SELECT
    SUM(cases)                                              AS total_cases,
    SUM(deaths)                                             AS total_deaths,
    ROUND(100.0 * SUM(deaths) / NULLIF(SUM(cases), 0), 2)   AS crude_cfr_pct
FROM clean_covid;

-- @query continent_summary
WITH country_totals AS (
    SELECT
        continent, country,
        MAX(population) AS population,
        SUM(cases)      AS cases,
        SUM(deaths)     AS deaths
    FROM clean_covid
    GROUP BY continent, country
)
SELECT
    continent,
    COUNT(*)                                                             AS countries,
    SUM(cases)                                                           AS cases,
    SUM(deaths)                                                          AS deaths,
    ROUND(100.0 * SUM(deaths) / NULLIF(SUM(cases), 0), 2)                AS cfr_pct,
    SUM(population)                                                      AS population_covered,
    ROUND(100000.0 * SUM(cases) / NULLIF(SUM(population), 0), 1)         AS cases_per_100k,
    ROUND(100000.0 * SUM(deaths) / NULLIF(SUM(population), 0), 1)        AS deaths_per_100k
FROM country_totals
GROUP BY continent
ORDER BY cases DESC;

-- @query africa_top10
WITH country_totals AS (
    SELECT
        country, MAX(population) AS population,
        SUM(cases) AS cases, SUM(deaths) AS deaths
    FROM clean_covid
    WHERE continent = 'Africa'
    GROUP BY country
)
SELECT
    country,
    cases,
    deaths,
    ROUND(100.0 * deaths / NULLIF(cases, 0), 2)                      AS cfr_pct,
    ROUND(100000.0 * cases / NULLIF(population, 0), 1)               AS cases_per_100k,
    ROUND(100000.0 * deaths / NULLIF(population, 0), 1)              AS deaths_per_100k
FROM country_totals
ORDER BY cases DESC
LIMIT 10;

-- @query top10_countries_by_cases
WITH country_totals AS (
    SELECT
        country, continent, MAX(population) AS population,
        SUM(cases) AS cases, SUM(deaths) AS deaths
    FROM clean_covid
    GROUP BY country, continent
)
SELECT
    country, continent, cases, deaths,
    ROUND(100.0 * deaths / NULLIF(cases, 0), 2)                      AS cfr_pct,
    ROUND(100000.0 * cases / NULLIF(population, 0), 1)               AS cases_per_100k
FROM country_totals
ORDER BY cases DESC
LIMIT 10;

-- @query monthly_global
SELECT
    year, month,
    SUM(cases)                                             AS cases,
    SUM(deaths)                                            AS deaths,
    ROUND(100.0 * SUM(deaths) / NULLIF(SUM(cases), 0), 2)   AS cfr_pct
FROM clean_covid
GROUP BY year, month
ORDER BY year, month;

-- @query cfr_large_outbreaks
WITH country_totals AS (
    SELECT country, SUM(cases) AS cases, SUM(deaths) AS deaths
    FROM clean_covid
    GROUP BY country
    HAVING SUM(cases) >= 10000
)
SELECT
    country, cases, deaths,
    ROUND(100.0 * deaths / cases, 2) AS cfr_pct
FROM country_totals
ORDER BY cfr_pct DESC
LIMIT 10;

-- @query nigeria_daily_rolling
WITH ng AS (
    SELECT date_iso, cases, deaths
    FROM clean_covid
    WHERE country = 'Nigeria'
),
rolling AS (
    SELECT
        date_iso,
        cases,
        deaths,
        ROUND(AVG(cases) OVER (ORDER BY date_iso ROWS BETWEEN 6 PRECEDING AND CURRENT ROW), 1) AS cases_7row_avg,
        SUM(cases) OVER (ORDER BY date_iso ROWS BETWEEN 6 PRECEDING AND CURRENT ROW)          AS cases_7row_sum
    FROM ng
)
SELECT date_iso, cases, cases_7row_sum, cases_7row_avg, deaths
FROM rolling
ORDER BY date_iso DESC
LIMIT 21;

-- @query extreme_daily_cases
SELECT
    date_iso, country, continent, cases, deaths
FROM clean_covid
ORDER BY cases DESC
LIMIT 10;
