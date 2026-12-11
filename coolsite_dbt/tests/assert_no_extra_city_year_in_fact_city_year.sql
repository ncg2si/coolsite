-- ===== 2. Check completeness =====
-- --- Expect: 0 rows
-- --- 2.a no extra city-year in gold fact_city_year that is not in silver
WITH s AS (
    SELECT DISTINCT city,year 
    FROM {{source('silver','weather_hourly')}})
SELECT g.city, g.year
FROM {{source('gold','fact_cooling_hours')}} AS g
LEFT JOIN s ON g.city = s.city AND g.year = s.year
WHERE s.city IS NULL
