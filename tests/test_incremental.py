import itertools
from datetime import UTC, date, datetime

import pytest
from pyspark.sql import Row

import storage
from incremental import fetch_window, get_watermarks, split_by_year
from spark_utils import get_spark


@pytest.fixture(scope="module")
def spark():
    return get_spark()


@pytest.fixture(autouse=True)
def local_data(tmp_path, monkeypatch):
    """Point storage at a temporary folder, so tests never touch data/."""
    monkeypatch.setattr(storage, "DATA", tmp_path)
    return tmp_path


def test_fetch_window_first_incremental_run():
    """Berlin after backfill: watermark 2025-12-31 23:00, run on 16 Nov 2026."""
    start, end = fetch_window(datetime(2025, 12, 31, 23, 0), date(2026, 11, 16))
    assert start == date(2025, 12, 24)  # watermark − 7 days (lookback)
    assert end == date(2026, 11, 9)  # today − 7 days (ERA5-Land delay)


def test_fetch_window_new_city_starts_1961():
    start, _ = fetch_window(None, date(2026, 11, 16))
    assert start == date(1961, 1, 1)


def test_fetch_window_crosses_year_boundary():
    """Run on 3 Jan 2027: end falls back into December 2026."""
    start, end = fetch_window(datetime(2026, 12, 26, 23, 0), date(2027, 1, 3))
    assert start == date(2026, 12, 19)
    assert end == date(2026, 12, 27)


# ---------- watermarks ----------
BERLIN_LAST = datetime(2026, 11, 14, 23, 0)
OSLO_LAST = datetime(1990, 6, 1, 2, 0)
BERLIN_NEW = datetime(2026, 11, 15, 23, 0)


def rows(spark):
    """Create dataframe for the watermark test"""
    return spark.createDataFrame(
        [
            Row(city="berlin", time=datetime(2024, 1, 1, 15, 0, tzinfo=UTC)),
            Row(city="berlin", time=datetime(2026, 11, 14, 23, 0, tzinfo=UTC)),
            Row(city="oslo", time=datetime(1990, 6, 1, 1, 0, tzinfo=UTC)),
            Row(city="oslo", time=datetime(1990, 6, 1, 2, 0, tzinfo=UTC)),
        ]
    )


def test_no_silver_no_watermarks(spark, local_data):
    """First run after a new installation: no silver yet, every city starts with a backfill in 1961"""

    assert get_watermarks(spark) == {}


def test_watermark_is_latest_datetime_per_city(spark, local_data):
    """Each city has many hours in silver: its watermark is its own latest hour, not another city's."""
    storage.write_table(rows(spark), "silver", "weather_hourly")
    wm = get_watermarks(spark)
    assert wm["berlin"] == BERLIN_LAST
    assert wm["oslo"] == OSLO_LAST


def test_failed_run_keeps_watermarks_next_run_moves_it(spark, local_data):
    """A run that fails before writing to silver leaves the watermark unchanged,
    so the next run starts from the same point; once a run writes a newer hour, the watermark moves."""
    # Given: silver up to 14 Nov 23:00
    storage.write_table(rows(spark), "silver", "weather_hourly")
    before = get_watermarks(spark)

    # When: a run fails (nothing written) → Then: watermark unchanged
    after_failed = get_watermarks(spark)
    assert after_failed == before

    # When: the next run appends a newer hour → Then: watermark moves
    new_row = spark.createDataFrame(
        [Row(city="berlin", time=datetime(2026, 11, 15, 23, 0, tzinfo=UTC))]
    )
    storage.write_table(new_row, "silver", "weather_hourly", mode="append")
    after = get_watermarks(spark)
    after_expected = {"berlin": BERLIN_NEW, "oslo": OSLO_LAST}
    assert after == after_expected


@pytest.mark.parametrize(
    "start, end, expected",
    [
        # inside one year → 1 chunk
        (
            date(2026, 11, 4),
            date(2026, 11, 12),
            [(date(2026, 11, 4), date(2026, 11, 12))],
        ),
        # crosses 1 January → 2 chunks
        (
            date(2025, 12, 24),
            date(2026, 11, 11),
            [
                (date(2025, 12, 24), date(2025, 12, 31)),
                (date(2026, 1, 1), date(2026, 11, 11)),
            ],
        ),
        # several years → one chunk per year, last one partial
        (
            date(1961, 1, 1),
            date(1963, 6, 30),
            [
                (date(1961, 1, 1), date(1961, 12, 31)),
                (date(1962, 1, 1), date(1962, 12, 31)),
                (date(1963, 1, 1), date(1963, 6, 30)),
            ],
        ),
        # single day
        (
            date(2026, 12, 31),
            date(2026, 12, 31),
            [(date(2026, 12, 31), date(2026, 12, 31))],
        ),
        # nothing to fetch (start after end) → empty list
        (date(2026, 11, 12), date(2026, 11, 11), []),
    ],
)
def test_split_by_year(start, end, expected):
    assert split_by_year(start, end) == expected


def test_chunks_never_cross_a_year():
    """Every chunk starts and ends in the same year, and chunks follow each other without gaps."""
    chunks = split_by_year(date(1961, 1, 1), date(2026, 11, 11))
    assert len(chunks) == 66  # 1961 … 2026
    for s, e in chunks:
        assert s.year == e.year
    for (_, prev_end), (next_start, _) in itertools.pairwise(chunks):
        assert (next_start - prev_end).days == 1


# ---------- both together ----------


def test_no_2027_chunk_on_3_january():
    """ERA5-Land is ~7 days late: on 3 Jan 2027 there is no 2027 data to fetch yet."""
    start, end = fetch_window(datetime(2026, 12, 26, 23, 0), date(2027, 1, 3))
    chunks = split_by_year(start, end)
    assert all(e.year == 2026 for _, e in chunks)


def test_first_2027_chunk_on_8_january():
    """8 Jan - 7 days = 1 Jan → the first 2027 chunk appears."""
    start, end = fetch_window(datetime(2026, 12, 31, 23, 0), date(2027, 1, 8))
    chunks = split_by_year(start, end)
    assert chunks[-1] == (date(2027, 1, 1), date(2027, 1, 1))
