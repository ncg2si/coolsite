-- --- 2.c no extra city-year-scenario in gold fact_cooling_hours  (that is not in silver x dim_scenario)

WITH s AS (
    SELECT DISTINCT city,year
    FROM {{source('silver','weather_hourly')}}
),
es AS (
    SELECT s.city,s.year,sc.scenario
    FROM s
    CROSS JOIN {{source('gold','dim_scenario')}}AS sc
)
SELECT DISTINCT g.city, g.year, g.scenario
FROM {{source('gold','fact_cooling_hours')}} AS g
LEFT JOIN es ON g.city = es.city AND g.year = es.year AND g.scenario = es.scenario
WHERE es.city IS NULL