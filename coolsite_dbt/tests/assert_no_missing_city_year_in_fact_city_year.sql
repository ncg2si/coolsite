-- --- 2.b no missing city-year in gold fact_city_year 
WITH s AS (
  SELECT DISTINCT city, year
  FROM {{source('silver','weather_hourly')}})
SELECT s.city, s.year
FROM s 
LEFT JOIN {{source('gold','fact_cooling_hours')}} AS g ON g.city = s.city AND g.year = s.year
WHERE g.city IS NULL
