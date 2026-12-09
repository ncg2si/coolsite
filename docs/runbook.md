# CoolSite runbook

How to start, check and repair the monthly Databricks job. Setup and deploy commands: see the [README](../README.md#run-it-on-databricks).

## First run: backfill
An empty workspace needs 23 cities × 1961–2025 – about 11,700 weighted Open-Meteo calls. One run stops cleanly after a budget of 5,000 calls, builds gold and ends successfully. Nothing is lost: every city-year is written to silver right away, and the next run continues from each city's watermark.

1. Run the job once a day until every city has data up to today − 7 days (about 3 runs; the free API allows about 10,000 calls per day):
   ```bash
   databricks bundle run incremental -t dev
   ```
2. Check the watermark (query below).
3. Turn on the monthly schedule: `pause_status: UNPAUSED` in `databricks.yml`, then `databricks bundle deploy -t prod`.

## Monthly run
1st of the month, 09:00 Europe/Berlin. Each city: fetch from watermark − 7 days to today − 7 days, validate, `MERGE` into silver, rebuild gold.

## Check after a run
```sql
-- 1. no duplicate hours (expect 0 rows)
SELECT city, time, COUNT(*) FROM <catalog>.silver.weather_hourly
GROUP BY city, time HAVING COUNT(*) > 1;

-- 2. watermark per city (expect run date − 7 days, 23:00 UTC)
SELECT city, MAX(time) AS watermark FROM <catalog>.silver.weather_hourly
GROUP BY city ORDER BY watermark;
```
Per city, the `MERGE` in `DESCRIBE HISTORY` should show 192 updated hours (the lookback) plus the new hours inserted.

## When something goes wrong

| Signal | Likely cause | What to do |
|---|---|---|
| E-mail: run failed | a window failed to download or validate; the log lists it (`… (ingest)` or `… (transform)`) | Read the run log. A failed download can be rerun at once. A failed validation is retried by the next run on a later day – the window then gets a new end date and a new bronze file. Rerunning is safe: `MERGE` on `(city, time)` never duplicates, and the watermark only moves after a successful write. |
| Log: `API quota exhausted` | daily API limit reached | Run again tomorrow. |
| Log: `daily budget reached` | normal during the backfill | Run again the next day. |
| Log: `exceeded budget` | more than 2 unusable hours in one file | Look at the quarantine table and the source; nothing was written for that window. |
| SQL alert: newest data older than 40 days | the job did not run (schedule paused, cluster error) | Check *Jobs → Runs*, then run the job by hand. |

Note: rerunning a window appends its bad rows to the quarantine table again (see *Known limitations* in the [README](../README.md#known-limitations)).
