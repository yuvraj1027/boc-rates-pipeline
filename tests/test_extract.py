from extract import to_rows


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
    assert str(df["date"].dtype).startswith("datetime64")
    assert df["value"].dtype == "float64"
