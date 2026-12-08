SELECT f.city,
                c.name AS city_name,
                c.my_group AS city_group,
                c.country,
                c.lat,c.lon,
                c.climate_class,
                c.climate_description,
                c.bws_annual_cat,
                c.bws_annual_label,
                c.bws_months_ge_4,
                -- time
                f.year,
                y.decade,

                --design
                f.scenario,
                s.label AS scenario_label,
                s.sort_order AS scenario_order,
                --mode
                f.mode,
                m.label AS mode_label,
                m.color AS mode_color,
                m.sort_order AS mode_order,
                m.uses_water,
                m.uses_chiller,

                -- measures
                f.hours,
                f.water_degree_hours,
                f.chiller_degree_hours,
                f.humidity_limited_hours



        FROM gold.fact_cooling_hours AS f
        JOIN gold.dim_city AS c ON f.city = c.city
        JOIN gold.dim_mode AS m ON f.mode = m.mode
        JOIN gold.dim_scenario AS s ON f.scenario = s.scenario
        JOIN gold.dim_year AS y ON f.year = y.year
        JOIN gold.fact_city_year AS cy ON f.city = cy.city AND f.year = cy.year    
        WHERE NOT cy.incomplete