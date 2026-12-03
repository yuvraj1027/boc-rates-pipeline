from datetime import date

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from extract import save_daily_parquet, to_rows


def test_to_rows_skips_missing_values():
    payload = {"observations": [
        {"d": "2026-11-02", "FXUSDCAD": {"v": "1.39"}, "V39079": {"v": ""}},
    ]}
    df = to_rows(payload)
    assert len(df) == 1
    assert df.iloc[0]["series"] == "FXUSDCAD"
    assert df.iloc[0]["value"] == 1.39


def test_to_rows_empty_payload():
    assert to_rows({}).empty


def test_to_rows_keeps_both_series_and_parses_types():
    payload = {"observations": [
        {"d": "2026-11-02", "FXUSDCAD": {"v": "1.3912"}, "V39079": {"v": "2.25"}},
        {"d": "2026-11-03", "FXUSDCAD": {"v": "1.3950"}},
    ]}
    df = to_rows(payload)
    assert len(df) == 3
    assert set(df["series"]) == {"FXUSDCAD", "V39079"}
    assert df.iloc[0]["obs_date"] == date(2026, 11, 2)
    assert df["value"].dtype == "float64"


def test_save_daily_parquet_writes_one_file_per_day_as_date(tmp_path):
    payload = {"observations": [
        {"d": "2026-11-02", "FXUSDCAD": {"v": "1.3912"}, "V39079": {"v": "2.25"}},
        {"d": "2026-11-03", "FXUSDCAD": {"v": "1.3950"}},
    ]}
    paths = save_daily_parquet(to_rows(payload), tmp_path)
    assert [p.name for p in paths] == ["rates_2026-11-02.parquet", "rates_2026-11-03.parquet"]

    schema = pq.read_schema(paths[0])
    assert schema.field("obs_date").type == pa.date32()   # BigQuery DATE
    assert len(pd.read_parquet(paths[0])) == 2
