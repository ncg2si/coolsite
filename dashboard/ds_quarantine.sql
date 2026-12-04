SELECT city,
    date_format(time,'yyyy-MM-dd HH:mm') AS time_utc,
    failed_rules,
    temperature_c,humidity_pct,dew_point_c,run_id
FROM silver.quarantine
ORDER BY time;