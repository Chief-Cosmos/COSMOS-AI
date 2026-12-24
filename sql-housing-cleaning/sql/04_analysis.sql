-- 04_analysis.sql — descriptive queries on the cleaned view (demonstration, not causal).

-- @query headline_kpis
SELECT
    COUNT(*)                                              AS homes,
    ROUND(AVG(price), 0)                                  AS avg_price,
    ROUND(AVG(avg_area_income), 0)                        AS avg_area_income,
    ROUND(AVG(avg_area_house_age), 2)                     AS avg_house_age_years,
    ROUND(AVG(avg_area_number_of_rooms), 2)               AS avg_rooms,
    ROUND(AVG(avg_area_number_of_bedrooms), 2)            AS avg_bedrooms,
    ROUND(AVG(price_per_room), 0)                         AS avg_price_per_room
FROM clean_housing
WHERE is_valid_row = 1;

-- @query price_by_state_top10
SELECT
    state_code,
    COUNT(*)               AS homes,
    ROUND(AVG(price), 0)   AS avg_price,
    ROUND(AVG(price_per_room), 0) AS avg_price_per_room,
    ROUND(AVG(avg_area_income), 0) AS avg_area_income
FROM clean_housing
WHERE is_valid_row = 1
GROUP BY state_code
HAVING COUNT(*) >= 25
ORDER BY avg_price DESC
LIMIT 10;

-- @query price_by_bedrooms
SELECT
    CAST(avg_area_number_of_bedrooms AS INTEGER) AS bedrooms,
    COUNT(*)                                     AS homes,
    ROUND(AVG(price), 0)                         AS avg_price,
    ROUND(AVG(avg_area_house_age), 2)            AS avg_house_age,
    ROUND(AVG(price_to_income_ratio), 1)         AS avg_price_to_income_ratio
FROM clean_housing
WHERE is_valid_row = 1
GROUP BY 1
ORDER BY bedrooms;

-- @query income_quartile_price
WITH quartiles AS (
    SELECT
        price, avg_area_income, avg_area_house_age,
        NTILE(4) OVER (ORDER BY avg_area_income) AS income_quartile
    FROM clean_housing
    WHERE is_valid_row = 1
)
SELECT
    income_quartile,
    COUNT(*)                           AS homes,
    ROUND(MIN(avg_area_income), 0)     AS income_from,
    ROUND(MAX(avg_area_income), 0)     AS income_to,
    ROUND(AVG(price), 0)               AS avg_price,
    ROUND(AVG(avg_area_house_age), 2)  AS avg_house_age
FROM quartiles
GROUP BY income_quartile
ORDER BY income_quartile;

-- @query highest_price_rows
SELECT
    city, state_code, postal_code,
    ROUND(price, 0)             AS price,
    ROUND(avg_area_income, 0)   AS avg_area_income,
    ROUND(avg_area_number_of_rooms, 1) AS rooms,
    ROUND(avg_area_house_age, 1) AS house_age
FROM clean_housing
WHERE is_valid_row = 1
ORDER BY price DESC
LIMIT 10;
