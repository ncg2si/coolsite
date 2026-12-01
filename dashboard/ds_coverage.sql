SELECT 
    COUNT(*) AS total_city_years,
    SUM(CASE WHEN NOT incomplete THEN 1 ELSE 0 END) AS complete_city_years,
    ROUND(SUM(total_hours) / SUM(expected_hours),4) AS coverage
FROM gold.fact_city_year