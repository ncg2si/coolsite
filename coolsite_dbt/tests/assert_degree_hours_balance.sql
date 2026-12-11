-- --- 3.b degree-hours: water + chiller degree-hours = SUM(max(T - a, 0)) from silver
-- ---     (the classification only splits the cooling demand, it never creates or loses it)
-- --- expect: 0 rows
WITH thr AS (
    SELECT scenario,
           CASE WHEN design = 'direct' THEN A
                ELSE T_return - (T_return - A) / eps_hx
           END AS a
    FROM {{source('gold','dim_scenario')}}
),
s AS (
    SELECT w.city, w.year, t.scenario,
           SUM(GREATEST(w.temperature_c - t.a, 0)) AS silver_degree_hours
    FROM {{source('silver','weather_hourly')}} AS w
    CROSS JOIN thr AS t
    GROUP BY w.city, w.year, t.scenario
),
g AS (
    SELECT city, year, scenario,
           SUM(water_degree_hours + chiller_degree_hours) AS gold_degree_hours
    FROM {{source('gold','fact_cooling_hours')}}
    GROUP BY city, year, scenario
)
SELECT g.city, g.year, g.scenario, g.gold_degree_hours, s.silver_degree_hours
FROM g
JOIN s ON g.city = s.city AND g.year = s.year AND g.scenario = s.scenario
WHERE ABS(g.gold_degree_hours - s.silver_degree_hours) > 0.01