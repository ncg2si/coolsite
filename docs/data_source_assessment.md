# Data source: why Open-Meteo (ERA5-Land)

## What the project needs
- **Hourly** values – the cooling mode is decided hour by hour.
- **Temperature, relative humidity and dew point** – humidity and dew point decide whether outside air or evaporative cooling can be used.
- **1961 to today** – to compare the 1961–1990 reference period with recent years.
- **All 23 cities, with one method** – to compare data-centre sites fairly, every city must come from the same model. Different stations, instruments or providers per city would make the differences between cities partly differences between measurements.
- **Free to use** for a non-commercial project.

## What I used and checked: Open-Meteo Historical Weather API
- **One model for every city and every year:** the request pins `models=era5_land` (`WEATHER_MODEL` in `src/contract.py`). Without it, the API's default "best match" mixes several models, and the source would change over time.
- **Profiled** the API response before writing the pipeline (Frankfurt, June–August 2026): data types, units, time zone (GMT), nulls, duplicate hours, gaps between hours, dew point ≤ temperature, row count. The row count showed that the end date is inclusive. These checks became rules of the [data contract](data_contract.md).
- **Read the pricing, terms and licence:** free tier for non-commercial use, limits 600 calls/min, 5,000/hour, 10,000/day; cost of a call checked with the calculator on the pricing page; licence CC BY 4.0 with attribution ([governance.md](governance.md)).
- **Loaded it:** 23 cities, 1961 to today, about 13 million hours, all through the data contract ([data_contract.md](data_contract.md)).
- **Found the publication delay in practice:** values at today − 5 days were sometimes null, so the pipeline loads only up to today − 7 days ([ADR-002](adr/ADR-002-incremental-loading.md)).

## Alternatives – compared on paper, not tested
Read in the providers' documentation; none of them was downloaded or tested.

| Source | What it offers | Why not used |
|---|---|---|
| ECA&D | station series from many providers | daily values only – no hours, no dew point |
| Meteostat | hourly station observations | different stations and instruments per city; gaps (filled with model data) |
| Copernicus CDS | the original ERA5-Land files | same data as Open-Meteo, but NetCDF/GRIB files, an account and a request queue; the fallback if Open-Meteo's limits or terms become a problem |

## Not done yet
- **Cross-check against station data (Meteostat)** for 2–3 cities, to see how far ERA5-Land is from real measurements – planned after the capstone.

## Sources
- Open-Meteo Historical Weather API: https://open-meteo.com/en/docs/historical-weather-api
- Open-Meteo licence and terms: https://open-meteo.com/en/licence · https://open-meteo.com/en/terms
- Meteostat: https://dev.meteostat.net
- ECA&D daily data: https://www.ecad.eu/dailydata/index.php
