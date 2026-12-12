# CoolSite – data model

Purpose, grain and keys of every table. Data flow: [architecture.md](architecture.md). Quality rules: [data_contract.md](data_contract.md).

## 1. Tables

| Table | Layer | Grain (one row =) | Key | Built from |
|---|---|---|---|---|
| bronze | raw | one API response for one city × load window | city + start + end + fetched_at | Open-Meteo API, saved unchanged as JSON |
| silver (`weather_hourly`) | clean | one hour of one city | city + time | bronze, after the data contract |
| quarantine | rejected | one rejected hour from one run | city + time (not unique: append-only) | bronze rows that broke a rule |
| `fact_cooling_hours` | gold | one city, year, scenario, mode | city + year + scenario + mode | silver → `classify` per scenario |
| `fact_city_year` | gold | one city, year | city + year | silver, hours counted directly |
| `dim_city` | gold | one city | city | `cities_all.csv` + `cities_water_stress.csv` |
| `dim_year` | gold | one calendar year | year | generated from the years in the facts |
| `dim_scenario` | gold | one cooling scenario | scenario | `data/seed/dim_scenario.csv` |
| `dim_mode` | gold | one cooling mode | mode | `data/seed/dim_mode.csv` |

Gold is fully recomputed from silver on every run.

### Where each table lives: laptop vs Databricks
The same code writes both; only `src/storage.py` and `src/paths.py` decide where (`ON_DATABRICKS`).

| Table | On my laptop | On Databricks (Unity Catalog `<catalog>`) |
|---|---|---|
| bronze | JSON files in `data/bronze/city=<city>/<start>_<end>__fetched_<UTC>.json` | the same files in the Volume `/Volumes/<catalog>/bronze/raw_files/` |
| silver | Parquet folder `data/silver/weather_hourly/`, partitioned by `city`, `year`; upsert = anti-join + union via a staging folder | Delta table `<catalog>.silver.weather_hourly`, no partitions; upsert = `MERGE` on `(city, time)`; Delta `CHECK` constraints |
| quarantine | Parquet folder `data/silver/quarantine/`, partitioned by `city`, `year`, append | Delta table `<catalog>.silver.quarantine`, no partitions, append |
| gold (6 tables) | Parquet folders `data/gold/<table>/`, overwritten every run | Delta tables `<catalog>.gold.<table>`, overwritten every run |
| seeds | CSV files in `data/seed/` | the same CSVs in the Volume `/Volumes/<catalog>/seed/files/` |

No partitions on Databricks on purpose: about 13 million rows is far below the size where partitioning pays off; it would only create many small files.

## 2. ER diagram (gold)

```mermaid
erDiagram
    dim_city     ||--o{ fact_cooling_hours : city
    dim_year     ||--o{ fact_cooling_hours : year
    dim_scenario ||--o{ fact_cooling_hours : scenario
    dim_mode     ||--o{ fact_cooling_hours : mode
    dim_city     ||--o{ fact_city_year     : city
    dim_year     ||--o{ fact_city_year     : year

    fact_cooling_hours {
        string city PK
        int    year PK
        string scenario PK
        string mode PK
        long   hours
        double water_degree_hours
        double chiller_degree_hours
        long   humidity_limited_hours
    }
    fact_city_year {
        string city PK
        int    year PK
        long   total_hours
        long   expected_hours
        boolean incomplete
    }
    dim_city {
        string city PK
        string name
        string country
        double lat
        double lon
        double bws_annual_score
    }
    dim_year {
        int    year PK
        string decade
        string reference_period
    }
    dim_scenario {
        string  scenario PK
        string  design
        boolean evap_assist
        double  A
    }
    dim_mode {
        string  mode PK
        boolean uses_water
        boolean uses_chiller
    }
```

`||--o{` = one row in the dimension, zero or many rows in the fact.

**Balance rule between the two facts:** every valid hour belongs to exactly one mode per scenario → per city × year × scenario, `SUM(fact_cooling_hours.hours) = fact_city_year.total_hours`.

## 3. Columns

### silver
| Column | Type | Meaning |
|---|---|---|
| city, year | string, int | city slug; calendar year (UTC) – partition columns locally (plain columns on Databricks) |
| time | timestamp | start of the hour, UTC |
| temperature_c, humidity_pct, dew_point_c | double, int, double | 2 m air temperature (°C), relative humidity (%), dew point (°C) |
| wet_bulb_c | double | wet-bulb temperature (°C), Stull (2011) |
| source_model, contract_version | string | `era5_land`; data contract version used |
| run_id, processed_at | string, timestamp | lineage: which run wrote the row, and when |

Quarantine has the raw hour plus `failed_rules` (array of rule IDs, e.g. `["DQ-07"]`), `run_id` and `processed_at`.

### fact_cooling_hours
| Column | Type | Meaning |
|---|---|---|
| city, year, scenario, mode | string, int, string, string | keys |
| hours | long | valid hours in this mode |
| water_degree_hours | double | K·h of cooling done with water – proxy for water demand |
| chiller_degree_hours | double | K·h of cooling done by the chiller – proxy for chiller electricity |
| humidity_limited_hours | long | hours in which outside air was too humid to use (direct design) |

All measures are additive. Degree-hours per hour (a = threshold of the scenario):

| mode | water_degree | chiller_degree |
|---|---|---|
| free | 0 | 0 |
| evaporative | T − a | 0 |
| hybrid | T − supply_after_evap | supply_after_evap − a |
| chiller | 0 | max(T − a, 0) |

Limitation: cool but humid hours run the chiller yet add 0 chiller degree-hours → they are counted in `humidity_limited_hours`.

### fact_city_year
| Column | Type | Meaning |
|---|---|---|
| city, year | string, int | keys |
| total_hours | long | valid hours in silver (additive) |
| expected_hours | long | 8,760 or 8,784 (additive) |
| coverage | double | total ÷ expected for this single year – never sum or average it |
| incomplete | boolean | coverage < 99.9 %; filter (e.g. hide the current year in trends) |

Coverage over a selection = `SUM(total_hours) / SUM(expected_hours)`, computed in the dashboard.

### dim_city
Main columns (full list: `data/seed/city_list_all.csv`, `cities_all.csv`):
`city` (key, slug) · `name` · `country` · `region` · `cw_region` · `regulatory_zone` (EU / EEA / non-EU) · `scope` (project / outlook) · `my_group` (FLAP-D / challenger) · `cw2026_tier`, `cw2026_rank` · `lat`, `lon` · `timezone` · `climate_class` (Köppen) · `pfaf_id` (Aqueduct river basin) · `bws_annual_score` (0–5), `bws_annual_cat`, `bws_annual_label` · `bws_months_ge_4` (months with monthly water-stress score ≥ 4).

**Baseline water stress** (WRI Aqueduct 4.0): the ratio of total water demand to available renewable surface and groundwater supplies. Water demand includes domestic, industrial, irrigation and livestock uses. Available renewable water supplies include the impact of upstream consumptive water users and large dams on downstream water availability. Higher values indicate more competition among users. Source: Kuzma et al. (2023), *Aqueduct 4.0: Updated Decision-Relevant Global Water Risk Indicators*, WRI.

**Reference year:** the baseline stands for 2019 – a trend value from monthly data 1979–2019 (10-year moving average + Theil–Sen regression), not a 40-year average. `bws_annual_score` is the demand-weighted average of the 12 monthly values; score thresholds: < 10 % low (0–1), 10–20 % low-medium (1–2), 20–40 % medium-high (2–3), 40–80 % high (3–4), > 80 % extremely high (4–5) (Aqueduct 4.0 technical note).

### dim_year
`year` (key) · `decade` (e.g. `1980s`) · `reference_period` (`before 1961` / `1961–1990` / `1991–2020` / `recent`; WMO reference periods).

### dim_scenario
One row per design + parameter set; values in `data/seed/dim_scenario.csv`. `classify` reads its parameters from this table.
Columns: `scenario` (key) · `sort_order` · `label` · `cooling_type` (`air`) · `design` (`direct` / `indirect`) · `evap_assist` (hybrid mode allowed?) · `A` · `dew_max`, `dew_min` (direct only) · `eps_evap` · `eps_hx`, `T_return` (indirect only) · `description` · `source`.
The threshold of the indirect design, T_return − (T_return − A) / eps_hx ≈ 22.7 °C, is computed in `classify`, not stored.

Parameter sources:
- A = 27 °C, dew point −9 … 15 °C: ASHRAE TC 9.9 recommended envelope.
- eps_evap = 0.8: ASHRAE Handbook – HVAC Systems and Equipment, ch. 41 (rigid-media direct evaporative coolers 70–95 %).
- eps_hx = 0.7: ASHRAE Handbook ch. 41 (indirect 40–80 %); Park & Seo (2018).
- T_return = 37 °C: A + 10 K server ΔT (STULZ: 10–15 K); lower bound, so conservative.

### dim_mode
One row per mode; values in `data/seed/dim_mode.csv`.
Columns: `mode` (key: free / evaporative / hybrid / chiller – must match `classify`) · `label` · `uses_water` · `uses_chiller` · `color` (hex) · `sort_order`.

## 4. Design decisions
- **Star schema with two facts**, because the data has two grains; the four dimensions are shared, so one filter on city or year applies to both facts.
- **Additive measures stored, ratios computed** (mode share, coverage over a selection) in the dashboard.
- **Grain stays yearly.** Silver keeps hourly data, so a monthly fact can be added later without rework. Operators consider water stress at site selection, not by switching modes per season (Google 2023, Equinix 2024).
- **Scenario parameters live in data**, not in code. A new assumption gets a new scenario row; existing rows are only edited to fix mistakes. Tests use their own fixed parameters.
- **Natural keys** (city slug, scenario name, mode name) – simple and readable at this size; surrogate integer keys would suit a larger warehouse.
- **Direct design in Europe: humidity, not heat, switches the chiller on.** With dew_max = 15 °C, 0 hybrid hours in the direct design (23 cities, 1961–2026), so the two direct scenarios agree there. Both are kept for hot, dry outlook cities (e.g. Riyadh), where hybrid hours may occur.
- **Indirect design:** with evaporative assist a pure chiller is never needed; without it, those hours become chiller hours (997 of 1,518 city-years).
- Time stored in UTC; silver is updated by an upsert on city + time ([ADR-002](adr/ADR-002-incremental-loading.md)).

## 5. Open items
- [ ] Zero-hour modes: one row per mode even with 0 hours (needed for charts)
- [x] Star-schema data tests: unique keys, referential integrity, completeness, balance – 22 dbt tests in `coolsite_dbt/` (run with `dbt test`)
- [ ] `iso3` in `dim_city` (only needed for country-level data such as Ember)
- [ ] Extensions: scenario `liquid_w40`; threshold slider via a temperature histogram (A only). The no-water variant is built: `air_direct_dry`, `air_indirect_dry`
