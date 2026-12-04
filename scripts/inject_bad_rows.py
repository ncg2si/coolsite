"""
copy a file from BRONZE then change two rows to violate data quality check:
temperature = 70,
rh = 120 %
create a new bronze file containing only 48 hours
run quality check with tranform_city_year
Run locally:      uv run -m scripts.inject_bad_rows
Run on Databricks (notebook, src + scripts on sys.path):
"""

import json

from ingest import latest_bronze_path, save_bronze
from paths import BRONZE
from transform import transform_city_year

CITY = "berlin"
START = "2025-01-01"
END = "2025-12-31"
START_NEW = "2025-06-15"
END_NEW = "2025-06-16"

if latest_bronze_path(CITY, START_NEW, END_NEW) is not None:
    raise SystemExit(f"{START_NEW} ... {END_NEW} already injected -> skipped")
file = max(
    (BRONZE / f"city={CITY.lower()}").glob(f"{START}_{END}__fetched_*.json")
)  # file exists in bronze
print(f"Copying from {file}")
data = json.loads(file.read_text())
hourly = data["hourly"]
keep = [i for i, t in enumerate(hourly["time"]) if START_NEW <= t[:10] <= END_NEW]
print(f"number of rows to write for date from {START_NEW} to {END_NEW}: {len(keep)}")
data["hourly"] = {col: [values[i] for i in keep] for col, values in hourly.items()}
print(data.keys())
print({col: len(v) for col, v in data["hourly"].items()})
# changing first two rows
data["hourly"]["temperature_2m"][0] = 70  # Set temperature to 70 on first row
data["hourly"]["relative_humidity_2m"][1] = 120  # Set rh to 120 % on the second row
data["note"] = "INJECTED TEST DATA"
# print({col: val for col, val in data["hourly"].items()})

save_bronze(
    data, city=CITY, start=START_NEW, end=END_NEW
)  # -> in bronze/city=berlin/2025-06-15_2025-06-16__fetched_*.json
transform_city_year(CITY, START_NEW, END_NEW)
