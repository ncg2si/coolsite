# CoolSite

[![CI](https://github.com/ncg2si/coolsite/actions/workflows/ci.yml/badge.svg)](https://github.com/ncg2si/coolsite/actions/workflows/ci.yml)

**An hourly climate data pipeline for data-centre site selection, on Azure Databricks.**
CoolSite covers 23 European cities: the five FLAP-D hubs, 17 other data-centre markets and one climate extreme (Luleå). For each city it answers: *in how many hours of the year can a data centre cool for free, and do the remaining hours cost water or electricity?*

![CoolSite dashboard: free-cooling map and water-vs-electricity scatter](docs/figures/dashboard_where.png)

**13.1 million hourly records** (23 cities × 65 years, since 1961) · bronze → silver → gold on Delta Lake · monthly incremental load · AI/BI dashboard

**Tech:** Azure Databricks · PySpark · Delta Lake · Unity Catalog · Databricks AI/BI · pytest · GitHub Actions

## The question behind it

The established data-centre hubs such as Frankfurt and London are short of grid power: a new connection can take up to ten years ([Banque de France, Eco Notepad 470](https://www.banque-france.fr/system/files/2026-11/Billet_470_VE.pdf)). So new capacity, especially for AI training, can move to other cities. There, two goals pull in different directions: saving electricity and saving water. The cheapest cooling is outside air. When the air is too warm or too humid, a site either evaporates water or runs chillers. How many hours fall into each mode depends on the local climate, and that is what CoolSite measures, hour by hour, for six cooling designs.

CoolSite covers **air-side cooling** only: direct and indirect outside air, with or without evaporative assist. Liquid cooling (direct-to-chip, immersion) is out of scope.

## What it does

- Loads **hourly ERA5-Land weather since 1961** (temperature, humidity, dew point) for 23 cities from the Open-Meteo API (**13.1 million validated hours**) and keeps it up to date with a monthly incremental load.
- Classifies every hour into a cooling mode (free · evaporative · hybrid · chiller) for **six cooling designs**, using ASHRAE-based thresholds and the wet-bulb temperature.
- Adds **water stress per river basin** (WRI Aqueduct 4.0) through a spatial join.
- Serves a **star schema** to an AI/BI dashboard: where can we cool for free, what does the rest cost, which design fits which site, and is it changing since the 1960s?

## Architecture

```mermaid
flowchart LR
    API["Open-Meteo API<br/>(ERA5-Land)"] --> BR["Bronze<br/>raw JSON"]
    BR --> VAL{"Data contract<br/>DQ-01…09"}
    VAL -->|valid| SV["Silver<br/>city × hour<br/>Delta MERGE"]
    VAL -->|invalid| Q["Quarantine<br/>with rule IDs"]
    SV --> GD["Gold<br/>star schema<br/>2 facts<br/>4 dims"]
    REF["Reference data<br/>water stress<br/>+ seeds"] --> GD
    GD --> DB["AI/BI<br/>dashboard"]
```

Runs on **Azure Databricks** (Unity Catalog, Delta Lake, Volumes) and locally with PySpark, with the same code. Only three small modules know where they run: the paths, the storage layer and the Spark session.

## Engineering highlights

| | |
|---|---|
| **Incremental load** | Monthly run with a watermark and a Delta `MERGE` on `(city, time)`: loading the same hour twice never creates a duplicate. Verified on a scheduled Databricks run (6 Dec 2026). |
| **Immutable bronze** | Every API response is stored unchanged as a new file, so a failed run or a changed pipeline is replayed without calling the API again. |
| **Data contract + quarantine** | Versioned contract (DQ-01…09): structural errors stop the run, bad rows go to a quarantine table, and Delta `CHECK` constraints on silver also guard my own wet-bulb calculation. |
| **Runs on its own** | Monthly Databricks job defined as code (Asset Bundle), e-mail on failure, and a SQL alert when the newest data is more than 40 days old. |
| **Same code, laptop or Databricks** | Only three small modules know where they run (paths, storage layer, Spark session); the pipeline logic is the same (Parquet locally, Delta in Unity Catalog on Databricks). |
| **Tested** | 56 pytest functions, at least one for every contract rule, run with ruff in GitHub Actions on every push and pull request to `main`; 22 dbt tests on gold (keys, references, completeness, balance), run with `dbt test`. |
| **Performance** | ~90 s → ~14 s per city-year on Databricks, found in the Spark UI: fewer Spark actions and fewer shuffle partitions. |
| **Data model** | Star schema in gold: two fact tables, four dimensions. Cooling thresholds live in `dim_scenario`, so a new design variant is a new row, not new code. |

Full explanation and evidence: [docs/engineering_highlights.md](docs/engineering_highlights.md)

![Same sites, different designs: share of cooling modes per city](docs/figures/dashboard_design.png)

![Data quality page: validated hours, coverage and the two rows that were injected on purpose and caught by quarantine](docs/figures/dashboard_quality.png)

## Tech stack

| Purpose | Tools |
|---|---|
| Platform | Azure Databricks (Unity Catalog, Volumes, Jobs, SQL warehouse) for production · local PySpark for development and tests, same code |
| Processing | Python · PySpark · SQL |
| Storage | Delta Lake (Databricks) · Parquet (local) |
| Orchestration | Databricks Asset Bundle (monthly job as code) |
| Serving | Databricks AI/BI dashboard |
| Quality and CI | data contract · Delta `CHECK` constraints · pytest · ruff · GitHub Actions · dbt tests (dbt_utils) on gold |
| Packaging | uv |
| Reference data (run once to build `dim_city`) | GeoPandas: spatial join river basin → water stress · rasterio: Köppen climate class per city |

## Repository layout

```
src/                 pipeline code: ingest, validate, transform, classify, aggregate, incremental, storage
workflows/           entry points: full pipeline and incremental load
tests/               pytest suite
coolsite_dbt/        dbt tests on the gold tables (dbt only tests, it builds nothing)
scripts/             one-off and demo scripts (failure demo, quarantine injection)
dashboard/           SQL behind the dashboard datasets
docs/                data contract, data model, architecture, decision records, figures
databricks.yml       the monthly job as a Databricks Asset Bundle
.github/workflows/   CI: ruff and pytest on every push and pull request to main
```

## Run it locally

```bash
uv sync
uv run pytest
uv run python workflows/incremental_pipeline.py          # bring all cities up to today − 7 days
```

Two optional environment variables, both read in `src/paths.py`. Without them the defaults apply:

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
- Deploy everything that runs on Databricks through the bundle: the code as a Python wheel, the dashboard (`.lvdash.json`) and the `CHECK` constraints. Today the dashboard SQL and the constraints are updated by hand
- Make the quarantine idempotent: write it with a `MERGE` on `(city, time)`, one row per bad hour with `first_seen` and `last_seen`, instead of appending a new row every time the lookback loads the hour again
- Add liquid-cooling designs: this needs new classification logic, not only new rows in `dim_scenario`

## Documentation

- [Engineering highlights](docs/engineering_highlights.md): full explanation and evidence for each highlight
- [Data contract](docs/data_contract.md): what the source must deliver (schema, rules DQ-01…09, severity policy) and what silver guarantees (CHECK constraints)
- [Data model](docs/data_model.md): grain, keys and columns of every table
- [ADR-002: Incremental loading](docs/adr/ADR-002-incremental-loading.md)
- [Architecture](docs/architecture.md): where each layer lives, locally and on Databricks
- [Runbook](docs/runbook.md): first run, checks after a run, what to do when a run fails
- [Project idea](docs/capstone_idea.md): problem, user, cooling modes and designs

## Data sources

Weather: [Open-Meteo Historical Weather API](https://open-meteo.com/) (ERA5-Land, Copernicus Climate Change Service). Water stress: [WRI Aqueduct 4.0](https://www.wri.org/research/aqueduct-40-updated-decision-relevant-global-water-risk-indicators) (Kuzma et al., 2023). Climate class: [Köppen-Geiger 1991–2020](https://www.nature.com/articles/s41597-023-02549-6) (Beck et al., 2023). City coordinates: Open-Meteo Geocoding API, based on [GeoNames](https://www.geonames.org). See [governance](docs/governance.md) for licences and attribution.

---
Capstone project, Data Engineering bootcamp (neuefische / SPICED), 2026 · Cam Lai Ngo
