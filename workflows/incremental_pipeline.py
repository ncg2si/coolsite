import inspect
import sys
from datetime import date
from pathlib import Path

# Path of this file. Works locally and on Databricks, where spark_python_task
# runs the file through exec() and __file__ is not defined.
this_file = Path(inspect.getfile(inspect.currentframe())).resolve()
src_path = this_file.parents[1] / "src"
sys.path.insert(0, str(src_path))
from aggregate import build_gold
from incremental import fetch_window, get_watermarks, split_by_year
from ingest import QuotaExhausted, api_cost, ingest_window, load_cities
from spark_utils import get_spark
from storage import read_table, table_exists
from transform import transform_city_year
from utils.log import get_logger

log = get_logger(this_file.stem)


MAX_INGEST_ERRORS_IN_A_ROW = 5  # API down or blocking → stop instead of hammering it


def silver_city_years(spark) -> set[tuple[str, int]]:
    """(city,year) pairs that already have rows in silver. Run once per run"""
    if not table_exists(spark, "silver", "weather_hourly"):
        return set()
    rows = (
        read_table(spark, "silver", "weather_hourly")
        .select("city", "year")
        .distinct()
        .collect()
    )
    return {(r["city"], r["year"]) for r in rows}


def run_incremental(cities, today: date, daily_budget: float = 5000) -> list[str]:
    """Bring every city up to today - 7 days . Backfill = a city without silver."""
    spark = get_spark()
    watermarks = get_watermarks(spark)
    in_silver = silver_city_years(spark)  # set of all (city,year) rows in silver
    calls_used, failures, errors_in_a_row = 0.0, [], 0

    for row in cities.itertuples():
        start, end = fetch_window(watermarks.get(row.city), today)
        log.info(
            f"{row.city}: watermark {watermarks.get(row.city)} -> window {start}..{end} "
        )
        for c_start, c_end in split_by_year(start, end):
            s, e = c_start.isoformat(), c_end.isoformat()
            cost = api_cost(s, e)
            if calls_used + cost > daily_budget:
                log.info(
                    f"daily budget ({daily_budget}) reached ({calls_used:.0f}) calls -> stop"
                )
                build_gold()
                return failures
            # 1 bronze
            try:
                status = ingest_window(row.city, row.lat, row.lon, s, e)
                errors_in_a_row = 0
            except QuotaExhausted as err:
                log.error(f"API quote exhausted ({err}) -> stop, run again tomorrow")
                build_gold()
                return failures
            except Exception:
                log.exception(f"{row.city} {s}..{e}: ingest FAILED -> skipped")
                failures.append(f"{row.city} {s}..{e} (ingest)")
                errors_in_a_row += 1
                if errors_in_a_row >= MAX_INGEST_ERRORS_IN_A_ROW:
                    log.error("too many ingest errors in a row -> stop")
                    build_gold()
                    return failures
                continue
            if status == "loaded":
                calls_used += cost
            # 2 silver (new bronze, or silver partition missing)

            if status == "loaded" or (row.city, c_start.year) not in in_silver:
                try:
                    transform_city_year(row.city, s, e)
                except Exception:  # noqa: BLE001 – one failing window must not stop the other cities; transform_city_year already logs the traceback
                    failures.append(f"{row.city} {s}..{e} (transform)")

    log.info(f"incremental run finished: {calls_used:.0f} API calls used")
    build_gold()
    return failures


if __name__ == "__main__":
    cities = load_cities()
    # cities = cities[cities["city"] == "madrid"]  # TEST: one city first
    failures = run_incremental(cities, today=date.today())
    if failures:
        log.error(f"{len(failures)} window(s) failed: {', '.join(failures)}")
        sys.exit(1)
    log.info("incremental run OK")
