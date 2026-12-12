# coolsite_dbt – data tests on gold

dbt only **tests** the gold tables that the PySpark pipeline builds; it builds nothing (never `dbt run` here).

**22 tests** on `<catalog>.gold` (and `silver.weather_hourly` for the comparisons):

| Group | Tests | Where |
|---|---|---|
| Keys | `unique` + `not_null` on the four dimensions; composite keys of both facts with `dbt_utils.unique_combination_of_columns` | `models/sources.yml` |
| References | every key in the facts exists in its dimension (`relationships`) | `models/sources.yml` |
| Completeness | no missing or extra city-years / city-year-scenarios between silver and gold | `tests/assert_no_*.sql` |
| Balance | hours and degree-hours in gold equal what silver implies | `tests/assert_*balance.sql` |

Singular tests return the violating rows; a test passes when the result is empty.

## Run

```bash
uv sync --group dbt          # dbt-databricks, pinned in uv.lock
cd coolsite_dbt
uv run dbt deps              # dbt_utils
uv run dbt test              # start the SQL warehouse first
```

Connection: `~/.dbt/profiles.yml` (outside the repo), profile `coolsite_dbt`, `auth_type: oauth`, schema `dbt_dev`.
