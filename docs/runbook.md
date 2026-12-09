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

## How to read the quarantine
`silver.quarantine` is a log, not a to-do list: rows are never edited or deleted. Each row is one bad hour from one run, with `failed_rules`, `run_id` and `processed_at`.

**Duplicates are expected.** The table is append-only, and every run re-fetches the last 8 days (lookback). A bad hour near the end of a window is therefore quarantined again by the next run – usually twice, more often if a window is rerun. Count distinct hours, not rows:
```sql
SELECT city, time, COUNT(*) AS times_seen, MAX(processed_at) AS last_seen
FROM <catalog>.silver.quarantine
GROUP BY city, time ORDER BY last_seen DESC;
```

**For each bad hour, find the cause and act where it comes from:**

| Cause | Action | Quarantine row |
|---|---|---|
| Source error (e.g. a temporary ERA5T value) | none – if the source corrects it within 7 days, the lookback loads the corrected hour into silver | keep as history |
| Rule too strict (a real value is blocked) | change the data contract, raise its version, reload the window | keep – it explains the contract change |
| Bug in my own code | fix the code, add a test, reload the window | keep |

**Resolved = the hour is in silver.** A quarantined hour that later reached silver needs no action:
```sql
SELECT q.city, q.time, s.time IS NOT NULL AS resolved
FROM (SELECT DISTINCT city, time FROM <catalog>.silver.quarantine) q
LEFT JOIN <catalog>.silver.weather_hourly s ON s.city = q.city AND s.time = q.time;
```

## After a change: what to deploy
The job runs its own copy of the code in the workspace, not the files on your laptop or in GitHub. A commit or a push changes nothing on Databricks.

| What you changed | What to do so the job uses it |
|---|---|
| Python code in `src/` or `workflows/` – including rules and thresholds in `src/contract.py` | `databricks bundle deploy -t prod` (or `-t dev` for the dev job) |
| `databricks.yml` – schedule, cluster, e-mail | `databricks bundle deploy -t prod` |
| A row rule in `src/contract.py` (`ROW_RULES`) | deploy, **and** run `src/constraints.py` once on Databricks – the `CHECK` constraints on silver are built from the same rules but are only updated by that script. Otherwise validation and table disagree, e.g. a looser rule lets a row through and the constraint then rejects the whole write |
| A seed CSV (`dim_mode`, `dim_scenario`, cities) | upload it to the Volume `/Volumes/<catalog>/seed/files/` – deploy does not copy seeds |
| Dashboard SQL in `dashboard/` | paste it into the dataset in the dashboard editor – the dashboard is not part of the bundle |
| Docs only (`docs/`, README) | nothing |

When a rule or threshold changes, also raise the version of the [data contract](data_contract.md) and add a line to its change log.

## Reference data (dimension tables)
All four dimension tables are rebuilt by `build_gold()` at the end of every run. A normal monthly run needs no manual step for them.

| Table | Built from | Changes when | What to do |
|---|---|---|---|
| `dim_year` | the years in `fact_city_year` (first to last) | automatically – the first data of 2030 adds the row 2030, decade `2030s`, reference period `recent` | nothing |
| `dim_mode` | `seed/dim_mode.csv` | a new cooling mode – this also needs new classification code | edit the CSV and the code together |
| `dim_scenario` | `seed/dim_scenario.csv` | a new variant of an existing design (other parameters) | add a row, upload the CSV, run the job |
| `dim_city` | `seed/cities_all.csv` + `seed/cities_water_stress.csv` | a new city | see below |

**Upload seeds:** locally they live in `data/seed/`; on Databricks in the Volume `/Volumes/<catalog>/seed/files/`. `databricks bundle deploy` does not copy them – upload a changed CSV by hand (Catalog Explorer → Volume → Upload).

**Two city lists – on purpose:**

| File | Cities | Used by |
|---|---|---|
| `seed/cities_all.csv` (+ `cities_water_stress.csv`) | 106 = the 23 in scope + 83 further markets | `dim_city` – already prepared for the next step |
| `seed/cities.csv` | 23, all `active = true` | the pipeline – only these are fetched, validated and loaded |

So `dim_city` has 106 rows, but the facts cover only 23 cities. The other 83 have no facts yet; the dashboard queries join from the facts, so they do not appear there.

**Switch on one of the 83 prepared cities:** add it to `seed/cities.csv` with `active = true`, upload the CSV, run the job. It has no watermark yet, so the job backfills it from 1961 – see *First run: backfill*.

**Add a completely new city (not in the 106):**
1. Add it to `seed/city_list_all.csv`, then run `src/build_cities.py` once – it geocodes the city and looks up its Köppen climate class → `cities_all.csv`.
2. Run `scripts/build_city_water_stress.py` once – it finds the river basin and its water stress (Aqueduct) → `cities_water_stress.csv`.
3. Continue as above: add it to `seed/cities.csv` with `active = true`, upload, run the job.
