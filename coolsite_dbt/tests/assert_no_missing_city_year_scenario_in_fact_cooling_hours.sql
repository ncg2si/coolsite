-- --- 2.d no missing city-year-scenario in gold fact_cooling_hours  (in silver x dim_scenario)

WITH s AS (
    SELECT DISTINCT city,year
    FROM {{source('silver','weather_hourly')}}
),
es AS (
    SELECT s.city,s.year,sc.scenario
    FROM s
    CROSS JOIN {{source('gold','dim_scenario')}} AS sc
)
SELECT DISTINCT es.city, es.year, es.scenario
FROM es
LEFT JOIN {{source('gold','fact_cooling_hours')}} as g ON g.city = es.city AND g.year = es.year AND g.scenario = es.scenario
WHERE g.city IS NULL
