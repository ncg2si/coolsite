-- ===== 3. Check Balance  =====
-- --- 3.a Every silver hour lands in exactly one mode, per scenario 
-- --- expect : 0 rows
WITH s AS (
SELECT city, year, COUNT(*) AS silver_hours
FROM {{source('silver','weather_hourly')}}
GROUP BY city,year),
g AS(
SELECT city,year,scenario, SUM(hours) AS gold_hours
FROM {{source('gold','fact_cooling_hours')}}
GROUP BY city,year,scenario)
SELECT g.city, g.year, g.scenario, g.gold_hours, s.silver_hours
FROM g
JOIN s ON g.city = s.city AND g.year = s.year 
WHERE g.gold_hours <> s.silver_hours