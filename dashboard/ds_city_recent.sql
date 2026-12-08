SELECT f.city,
            c.name                 AS city_name,
            c.my_group AS city_group,
        c.lat, c.lon,
        c.bws_annual_cat,
        c.bws_annual_label,
        c.climate_description,
        f.scenario,
        s.label                AS scenario_label,
                
        SUM(CASE WHEN m.mode = 'free' THEN f.hours ELSE 0 END) / SUM(f.hours) AS free_share,
        SUM(CASE WHEN m.uses_water THEN f.hours ELSE 0 END) / SUM(f.hours) AS water_share,
        SUM(CASE WHEN m.uses_chiller THEN f.hours ELSE 0 END) / SUM(f.hours) AS chiller_share
        FROM gold.fact_cooling_hours AS f
        JOIN gold.dim_city AS c ON f.city = c.city
        JOIN gold.dim_mode AS m ON f.mode = m.mode
        JOIN gold.dim_scenario AS s ON f.scenario = s.scenario
        JOIN gold.dim_year AS y ON f.year = y.year
        JOIN gold.fact_city_year AS cy ON f.city = cy.city AND f.year = cy.year    
        WHERE NOT cy.incomplete AND f.year BETWEEN 2016 AND 2025
        GROUP BY c.name, f.city, c.lat,c.lon, c.bws_annual_cat, c.bws_annual_label, f.scenario, s.label ,c.climate_description, c.my_group