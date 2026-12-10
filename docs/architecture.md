# CoolSite – architecture

How data flows from the sources to the dashboard. Table details (grain, keys, columns): [data_model.md](data_model.md). Quality rules: [data_contract.md](data_contract.md).

```mermaid
flowchart TB
    subgraph TS["Weather – time series (incremental)"]
        direction LR
        OM["Open-Meteo API<br/>ERA5-Land"] --> BR["Bronze<br/>raw JSON, immutable"]
        BR --> VAL{"Validate<br/>DQ-01…09"}
        VAL -- valid --> SV["Silver<br/>city × hour<br/>MERGE on (city, time)"]
        VAL -- invalid --> Q["Quarantine<br/>with rule IDs"]
        SV --> CL["Classify<br/>per scenario"]
    end

    subgraph RF["Reference data – static"]
        direction LR
        AQ["Aqueduct 4.0<br/>water stress"]
        SEED["Seeds<br/>cities, scenarios, modes"]
        EM["Ember<br/>renewable share"]:::next
    end

    CL --> GD["Gold – star schema<br/>2 facts + 4 dimensions"]
    RF --> GD
    GD --> DB["Databricks AI/BI<br/>dashboard"]

    classDef next stroke-dasharray: 5 5,color:#888
```

Dashed = next (not built).

## Where it runs

The same code runs in two places. `src/storage.py` hides the difference: every read and write goes through `read_table`, `write_table`, `table_exists` and `merge_into`.

| | Local (development, tests) | Azure Databricks (production) |
|---|---|---|
| Compute | PySpark on a laptop | classic cluster (backfill, tuning with the Spark UI); SQL warehouse (dashboard) |
| Bronze | `data/bronze/` | Unity Catalog Volume `/Volumes/<catalog>/bronze/raw_files` |
| Silver, quarantine, gold | Parquet folders; silver partitioned by `city`, `year` | Delta tables in Unity Catalog (`<catalog>.silver.*`, `<catalog>.gold.*`), **not partitioned** – the data is far below the size where partitioning pays off |
| Silver upsert | rewrite the affected `city`/`year` partition (anti-join) | Delta `MERGE` on `(city, time)` |
| Data quality on write | contract rules in `validate.py` | the same rules, plus Delta `CHECK` constraints on silver |
| Seeds | `data/seed/` | Volume `/Volumes/<catalog>/seed/files` – upload a changed seed CSV before rebuilding gold |

## Loads

- **Backfill (done):** 1961–2025, one bronze file per city × year; 23 cities, 1,495 city-years, 13.1 M hours.
- **Incremental:** watermark = latest hour per city in silver; fetch window = watermark − 7 days to today − 7 days (ERA5-Land arrives about 5 days late); a window crossing 1 January is split per year. First incremental run on Databricks on 2 Dec 2026; scheduled job run on 6 Dec 2026: per city 192 lookback hours updated, 24 new hours inserted, no duplicates. Details: [ADR-002](adr/ADR-002-incremental-loading.md).
- **Schedule:** monthly is enough for a siting decision based on yearly sums. A Databricks job defined as an Asset Bundle (`databricks.yml`): 1st of the month, e-mail on failure; the schedule ships paused ([runbook](runbook.md)).
- **Gold** is rebuilt from silver at the end of every run.

## Reference data

- **Water stress (static):** WRI Aqueduct 4.0, downloaded once; a one-off script joins each city point to its river basin (spatial join) → `dim_city`.
- **Seeds (in Git):** city list, cooling scenarios (parameters), cooling modes.
- **83 global outlook cities:** raw data already in bronze; not switched on until their quality checks pass ([cities.md](cities.md)).

## Next

- Ember renewable share per country
- A Power BI report on the same gold tables (after the capstone)
