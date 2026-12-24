-- 02_clean.sql — staging view + parsed, typed, analysis-ready view.
-- Works on SQLite 3.25+ (uses CTEs and string functions only).

DROP VIEW IF EXISTS stg_housing;
CREATE VIEW stg_housing AS
SELECT DISTINCT
    ROUND(avg_area_income, 2)             AS avg_area_income,
    ROUND(avg_area_house_age, 2)          AS avg_area_house_age,
    ROUND(avg_area_number_of_rooms, 2)    AS avg_area_number_of_rooms,
    ROUND(avg_area_number_of_bedrooms, 2) AS avg_area_number_of_bedrooms,
    ROUND(area_population, 0)             AS area_population,
    ROUND(price, 2)                       AS price,
    TRIM(address)                         AS address
FROM raw_housing
WHERE address IS NOT NULL
  AND TRIM(address) <> '';

DROP VIEW IF EXISTS clean_housing;
CREATE VIEW clean_housing AS
WITH parsed AS (
    SELECT
        avg_area_income,
        avg_area_house_age,
        avg_area_number_of_rooms,
        avg_area_number_of_bedrooms,
        area_population,
        price,
        address,
        -- The source packs street + newline + "City, ST ZIP" into one field.
        TRIM(SUBSTR(address, 1, INSTR(address, CHAR(10)) - 1))      AS street,
        TRIM(SUBSTR(address, INSTR(address, CHAR(10)) + 1))          AS city_state_zip
    FROM stg_housing
    WHERE INSTR(address, CHAR(10)) > 0
),
zip_parsed AS (
    SELECT
        *,
        -- ZIP is 5 digits, or 10 characters with the ZIP+4 hyphen (e.g. 37010-5101).
        CASE
            WHEN SUBSTR(city_state_zip, LENGTH(city_state_zip) - 4, 1) = '-'
                THEN SUBSTR(city_state_zip, -10)
            ELSE SUBSTR(city_state_zip, -5)
        END AS postal_code,
        TRIM(
            SUBSTR(
                city_state_zip,
                1,
                LENGTH(city_state_zip) - CASE
                    WHEN SUBSTR(city_state_zip, LENGTH(city_state_zip) - 4, 1) = '-' THEN 11
                    ELSE 6
                END
            )
        ) AS city_state
    FROM parsed
),
split AS (
    SELECT
        *,
        -- State / territory / APO-FPO code is the final two characters ("NE", "AP", "PR", ...).
        SUBSTR(city_state, -2)                                        AS state_code,
        RTRIM(TRIM(SUBSTR(city_state, 1, LENGTH(city_state) - 3)), ',') AS city
    FROM zip_parsed
)
SELECT
    avg_area_income,
    avg_area_house_age,
    avg_area_number_of_rooms,
    avg_area_number_of_bedrooms,
    area_population,
    price,
    street,
    city,
    state_code,
    postal_code,
    ROUND(price / NULLIF(avg_area_number_of_rooms, 0), 2) AS price_per_room,
    ROUND(price / NULLIF(avg_area_income, 0), 2)          AS price_to_income_ratio,
    CASE
        WHEN avg_area_income > 0
         AND avg_area_house_age > 0
         AND avg_area_number_of_rooms > 0
         AND avg_area_number_of_bedrooms > 0
         AND area_population > 0
         AND price > 0
         AND state_code GLOB '[A-Z][A-Z]'
         AND postal_code GLOB '[0-9][0-9][0-9][0-9][0-9]*'
            THEN 1 ELSE 0
    END AS is_valid_row
FROM split;
