# CoolSite

[![CI](https://github.com/ncg2si/coolsite/actions/workflows/ci.yml/badge.svg)](https://github.com/ncg2si/coolsite/actions/workflows/ci.yml)

**An hourly climate data pipeline for data-centre site selection, on Azure Databricks.**
For 23 European data-centre markets, CoolSite answers: *in how many hours of the year can a data centre cool for free – and do the remaining hours cost water or electricity?*

![CoolSite dashboard: free-cooling map and water-vs-electricity scatter](docs/figures/dashboard_where.png)

**13.1 million hourly records** (23 cities × 65 years, since 1961) · bronze → silver → gold on Delta Lake · monthly incremental load · AI/BI dashboard

**Tech:** Azure Databricks · PySpark · Delta Lake · Unity Catalog · Databricks AI/BI · pytest · GitHub Actions

## The question behind it

The established data-centre hubs such as Frankfurt and London are short of grid power – a new connection can take up to ten years – so new capacity, especially for AI training, moves to other cities. There, two goals pull in different directions: saving electricity and saving water. The cheapest cooling is outside air. When the air is too warm or too humid, a site either evaporates water or runs chillers. How many hours fall into each mode depends on the local climate – and that is what CoolSite measures, hour by hour, for six cooling designs.

CoolSite covers **air-side cooling** only – direct and indirect outside air, with or without evaporative assist. Liquid cooling (direct-to-chip, immersion) is out of scope.

## What it does

- Loads **hourly ERA5-Land weather since 1961** (temperature, humidity, dew point) for 23 cities from the Open-Meteo API – **13.1 million validated hours** – and keeps it up to date with a monthly incremental load.
- Classifies every hour into a cooling mode (free · evaporative · hybrid · chiller) for **six cooling designs**, using ASHRAE-based thresholds and the wet-bulb temperature.
- Adds **water stress per river basin** (WRI Aqueduct 4.0) through a spatial join.
- Serves a **star schema** to an AI/BI dashboard: where can we cool for free, what does the rest cost, which design fits which site, and is it changing since the 1960s?

## Architecture

```mermaid
flowchart LR
    API["Open-Meteo API<br/>ERA5-Land"] --> BR["Bronze<br/>raw JSON, immutable"]
    BR --> VAL{"Data contract<br/>DQ-01…09"}
    VAL -- valid --> SV["Silver<br/>one row per city × hour<br/>Delta MERGE"]
    VAL -- invalid --> Q["Quarantine<br/>with rule IDs"]
    SV --> GD["Gold – star schema<br/>2 facts + 4 dimensions"]
    REF["Reference data<br/>Aqueduct water stress, seeds"] --> GD
    GD --> DB["AI/BI dashboard"]
```

Runs on **Azure Databricks** (Unity Catalog, Delta Lake, Volumes) and locally with PySpark – with the same code. Only three small modules know where they run: the paths, the storage layer and the Spark session.

## Engineering highlights

| | |
|---|---|
| **Incremental load** | One backfill 1961–2025, then a monthly incremental run. **Watermark** = the latest hour per city already in silver; it is derived on every run, not stored, so a failed run cannot move it. **Fetch window:** from 7 days *before* the watermark (to pick up late corrections of recent days) up to 7 days *before today* (ERA5-Land is published with a delay of about 5 days). **Upsert:** silver is updated with a Delta `MERGE` on `(city, time)` – an hour that already exists is updated, a new hour is inserted – so loading the same hour twice never creates a duplicate. **Tested on Databricks:** scheduled job run on 6 Dec 2026, watermark 28 Nov 23:00 → fetch window 21–29 Nov. Per city, 21–28 Nov (192 hours) already in silver → updated; 29 Nov (24 hours) new → inserted. No duplicate `(city, time)` keys. |
| **Immutable bronze** | Every fetch is a new file named `<start>_<end>__fetched_<UTC>.json`. A failed run restarts from the same watermark without calling the API again for windows already in bronze (failure demo: `scripts/failure_demo.py`). |
| **Data contract + quarantine** | Structural gate (DQ-01/02), dataset rules (time range, duplicates, gaps) and row rules (DQ-06…09). Invalid rows go to a quarantine table with the IDs of the rules they broke. A configurable error budget decides when a file fails the run (default: more than 2 unusable hours per file). Delta `CHECK` constraints on silver enforce the row rules again at write time, plus two the contract does not cover: the keys `(city, time)` are never null, and the computed wet-bulb temperature is plausible (between dew point − 1 °C and air temperature + 1 °C) – a guard against bugs in my own calculation, not in the source data. |
| **Runs on its own** | A monthly Databricks job, defined as code in `databricks.yml` (Databricks Asset Bundle): 1st of each month, 09:00 Europe/Berlin, e-mail on failure (the schedule ships paused – set `pause_status: UNPAUSED` to turn it on). A SQL alert fires when the newest data is more than 40 days old – it catches a job that did not run at all. |
| **Same code, laptop or Databricks** | Locally, silver is Parquet partitioned by city and year, and the upsert is an anti-join plus union. On Databricks, it is one unpartitioned Delta table in Unity Catalog and the upsert is a `MERGE` – the data is far below the size where partitioning pays off. |
| **Tested** | pytest suite (56 test functions: classification, validation, incremental windows, watermarks, upserts, storage); every data contract rule DQ-01…09 has at least one unit test. The suite runs with ruff in GitHub Actions on every push and pull request. 18 SQL checks on gold (unique keys, completeness in both directions, hours and degree-hours conserved, referential integrity). `scripts/inject_bad_rows.py` injects two bad hours to prove the quarantine fires. |
| **Performance** | Cut from ~90 s to ~14 s per city-year on Databricks by reading the Spark UI and combining many small Spark actions. |
| **Data model** | `fact_cooling_hours` (city × year × design × mode) and `fact_city_year` (completeness per city-year) with `dim_city`, `dim_year`, `dim_scenario`, `dim_mode`. Thresholds live in `dim_scenario`, so a new variant of a cooling design is a new row, not new code. |

![Same sites, different designs: share of cooling modes per city](docs/figures/dashboard_design.png)

![Data quality page: validated hours, coverage and the two rows that were injected on purpose and caught by quarantine](docs/figures/dashboard_quality.png)

## Tech stack

Python · PySpark · Delta Lake · Azure Databricks (Unity Catalog, Volumes, Jobs, Asset Bundles, SQL warehouse, AI/BI dashboards) · SQL · pytest · ruff · uv · GitHub Actions · GeoPandas · rasterio (used once to add river basin and climate class to `dim_city`)

## Repository layout

```
src/                 pipeline code: ingest, validate, transform, classify, aggregate, incremental, storage
workflows/           entry points: full pipeline and incremental load
tests/               pytest suite; tests/manual/ holds the SQL checks on gold
scripts/             one-off and demo scripts (failure demo, quarantine injection)
dashboard/           SQL behind the dashboard datasets
docs/                data contract, data model, architecture, decision records, figures
databricks.yml       the monthly job as a Databricks Asset Bundle
.github/workflows/   CI: ruff and pytest on every push and pull request
```

## Run it locally

```bash
uv sync
uv run pytest
uv run python workflows/incremental_pipeline.py          # bring all cities up to today − 7 days
```

Two optional environment variables, both read in `src/paths.py` – without them the defaults apply:

| Variable | Default | Change it when |
|---|---|---|
| `COOLSITE_DATA` | `data/` in the repo | you want to test on a copy of the data, so the real silver is never touched, e.g. `export COOLSITE_DATA=/tmp/coolsite_test` |
| `COOLSITE_CATALOG` | the Unity Catalog of my workspace | you run it in your own Databricks workspace (set it as an environment variable on the job cluster) |

## Run it on Databricks

With the Databricks CLI and a configured profile:

```bash
databricks bundle validate -t dev
databricks bundle deploy -t dev            # creates the job; schedules stay paused in dev
databricks bundle run incremental -t dev   # run it once now
```

`-t prod` deploys the production job. Its schedule is paused in `databricks.yml`; set `pause_status: UNPAUSED` to run it every month.

First run: the backfill needs about 3 runs, one per day (API limit). Monitoring, checks and what to do when a run fails: [docs/runbook.md](docs/runbook.md).

## Known limitations

- **Wet-bulb temperature** uses the Stull (2011) approximation, valid for −20 to 50 °C and 5–99 % humidity at sea-level pressure ([details](docs/capstone_idea.md)). About 226,000 of 13.1 million hours fall slightly outside dew point ≤ wet-bulb ≤ air temperature (by at most 0.24 °C), all near saturation or in extreme cold; none of them changes a cooling mode.
- **Quarantine is not idempotent:** bad rows are appended, so the 7-day lookback or a rerun stores the same bad hour again; count distinct `(city, time)` (see the [runbook](docs/runbook.md#how-to-read-the-quarantine)).
- **Gold is rebuilt table by table**, not swapped atomically: a failure in the middle of a gold build can leave old and new tables side by side until the next run.
- **Water stress** is a long-term basin average (Aqueduct), not a drought indicator.
- **ERA5-Land is a model on a 0.1° grid**, not station data: local effects such as urban heat are smoothed.

## What's next

- Switch on the 83 further markets whose raw data is already in bronze, once their quality checks pass
- Add the renewable share of electricity per country (Ember) as a reference table
- Deploy everything that runs on Databricks through the bundle: the code as a Python wheel, the dashboard (`.lvdash.json`) and the `CHECK` constraints – today the dashboard SQL and the constraints are updated by hand
- Make the quarantine idempotent: write it with a `MERGE` on `(city, time)` – one row per bad hour with `first_seen` and `last_seen` – instead of appending a new row every time the lookback loads the hour again
- Add liquid-cooling designs – this needs new classification logic, not only new rows in `dim_scenario`

## Documentation

- [Data contract](docs/data_contract.md) – what the source must deliver (schema, rules DQ-01…09, severity policy) and what silver guarantees (CHECK constraints)
- [Data model](docs/data_model.md) – grain, keys and columns of every table
- [ADR-002: Incremental loading](docs/adr/ADR-002-incremental-loading.md)
- [Architecture](docs/architecture.md) – where each layer lives, locally and on Databricks
- [Runbook](docs/runbook.md) – first run, checks after a run, what to do when a run fails
- [Project idea](docs/capstone_idea.md) – problem, user, cooling modes and designs

## Data sources

Weather: [Open-Meteo Historical Weather API](https://open-meteo.com/) (ERA5-Land, Copernicus Climate Change Service). Water stress: WRI Aqueduct 4.0 (Kuzma et al., 2023). See [governance](docs/governance.md) for licences and attribution.

---
Capstone project, Data Engineering bootcamp (neuefische / SPICED), 2026 · Cam Lai Ngo
