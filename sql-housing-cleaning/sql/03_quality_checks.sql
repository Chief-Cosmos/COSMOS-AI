-- 03_quality_checks.sql — each block is executed by run_sql.py and written to the report.

-- @query profile_raw
SELECT
    COUNT(*)                                   AS raw_rows,
    COUNT(DISTINCT address)                    AS distinct_addresses,
    SUM(CASE WHEN address IS NULL OR TRIM(address) = '' THEN 1 ELSE 0 END) AS blank_addresses,
    SUM(CASE WHEN avg_area_income IS NULL THEN 1 ELSE 0 END)               AS null_income,
    SUM(CASE WHEN price IS NULL THEN 1 ELSE 0 END)                         AS null_price
FROM raw_housing;

-- @query duplicate_check
SELECT
    avg_area_income, avg_area_house_age, avg_area_number_of_rooms,
    avg_area_number_of_bedrooms, area_population, price, address,
    COUNT(*) AS copies
FROM raw_housing
GROUP BY 1,2,3,4,5,6,7
HAVING COUNT(*) > 1;

-- @query range_checks
SELECT
    SUM(CASE WHEN avg_area_income <= 0 THEN 1 ELSE 0 END)             AS non_positive_income,
    SUM(CASE WHEN avg_area_house_age <= 0 THEN 1 ELSE 0 END)          AS non_positive_house_age,
    SUM(CASE WHEN avg_area_number_of_rooms <= 0 THEN 1 ELSE 0 END)    AS non_positive_rooms,
    SUM(CASE WHEN avg_area_number_of_bedrooms <= 0 THEN 1 ELSE 0 END) AS non_positive_bedrooms,
    SUM(CASE WHEN area_population <= 0 THEN 1 ELSE 0 END)             AS non_positive_population,
    SUM(CASE WHEN price <= 0 THEN 1 ELSE 0 END)                       AS non_positive_price
FROM raw_housing;

-- @query address_parsing
SELECT
    COUNT(*)                                             AS clean_rows,
    SUM(CASE WHEN is_valid_row = 1 THEN 1 ELSE 0 END)    AS valid_rows,
    SUM(CASE WHEN is_valid_row = 0 THEN 1 ELSE 0 END)    AS invalid_rows,
    SUM(CASE WHEN street IS NULL OR street = '' THEN 1 ELSE 0 END) AS blank_street,
    SUM(CASE WHEN city IS NULL OR city = '' THEN 1 ELSE 0 END)     AS blank_city,
    SUM(CASE WHEN state_code GLOB '[A-Z][A-Z]' THEN 1 ELSE 0 END)  AS valid_state_codes,
    COUNT(DISTINCT state_code)                            AS distinct_states,
    SUM(CASE WHEN postal_code GLOB '[0-9][0-9][0-9][0-9][0-9]*' THEN 1 ELSE 0 END) AS valid_postal_codes
FROM clean_housing;

-- @query outlier_scan
WITH metrics AS (
    SELECT 'Avg. Area Income' AS metric, avg_area_income AS value FROM clean_housing
    UNION ALL SELECT 'Avg. Area House Age',          avg_area_house_age          FROM clean_housing
    UNION ALL SELECT 'Avg. Area Number of Rooms',    avg_area_number_of_rooms    FROM clean_housing
    UNION ALL SELECT 'Avg. Area Number of Bedrooms', avg_area_number_of_bedrooms FROM clean_housing
    UNION ALL SELECT 'Area Population',              area_population             FROM clean_housing
    UNION ALL SELECT 'Price',                        price                       FROM clean_housing
),
ranked AS (
    SELECT metric, value,
           PERCENT_RANK() OVER (PARTITION BY metric ORDER BY value) AS pr
    FROM metrics
    WHERE value IS NOT NULL
),
bounds AS (
    SELECT metric,
           MIN(CASE WHEN pr >= 0.25 THEN value END) AS q1,
           MIN(CASE WHEN pr >= 0.75 THEN value END) AS q3
    FROM ranked
    GROUP BY metric
),
flagged AS (
    SELECT r.metric, r.value, b.q1, b.q3,
           CASE WHEN r.value < b.q1 - 1.5 * (b.q3 - b.q1)
                  OR r.value > b.q3 + 1.5 * (b.q3 - b.q1)
                THEN 1 ELSE 0 END AS is_outlier
    FROM ranked r
    JOIN bounds b USING (metric)
)
SELECT
    metric,
    COUNT(*)                                             AS n,
    ROUND(q1, 2)                                         AS q1,
    ROUND(q3, 2)                                         AS q3,
    ROUND(q1 - 1.5 * (q3 - q1), 2)                       AS lower_fence,
    ROUND(q3 + 1.5 * (q3 - q1), 2)                       AS upper_fence,
    SUM(is_outlier)                                      AS outlier_rows,
    ROUND(100.0 * SUM(is_outlier) / COUNT(*), 2)         AS outlier_pct
FROM flagged
GROUP BY metric, q1, q3
ORDER BY outlier_rows DESC;
