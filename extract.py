"""Extract Bank of Canada exchange rates and the policy rate from the Valet API.

Series:
    FXUSDCAD  USD/CAD daily exchange rate
    V39079    Target for the overnight rate (policy interest rate)

Usage:
    python extract.py                                   # last 7 days
    python extract.py --start 2026-11-23 --end 2026-11-29
"""

import argparse
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import requests

VALET_URL = "https://www.bankofcanada.ca/valet/observations/{series}/json"
SERIES = ("FXUSDCAD", "V39079")
TIMEOUT_SECONDS = 10
COLUMNS = ["date", "series", "value"]


def fetch_observations(start: date, end: date, series=SERIES) -> dict:
    """Call the Valet API and return the raw JSON payload.

    Network and HTTP errors are not caught here on purpose: a failed fetch
    should stop the pipeline, not quietly produce an empty file.
    """
    url = VALET_URL.format(series=",".join(series))
    params = {"start_date": start.isoformat(), "end_date": end.isoformat()}
    response = requests.get(url, params=params, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    return response.json()


def to_rows(payload: dict) -> pd.DataFrame:
    """Flatten a Valet payload into one row per (date, series, value).

    Observations with a missing or blank value are skipped. An empty payload
    (weekends, holidays) gives an empty DataFrame, not an error.
    """
    rows = []
    for obs in payload.get("observations", []):
        day = obs.get("d")
        for key, cell in obs.items():
            if key == "d" or not isinstance(cell, dict):
                continue
            raw = cell.get("v")
            if raw is None or str(raw).strip() == "":
                continue
            rows.append({"date": day, "series": key, "value": float(raw)})

    df = pd.DataFrame(rows, columns=COLUMNS)
    df["date"] = pd.to_datetime(df["date"])
    df["value"] = df["value"].astype("float64")
    return df


def save_parquet(df: pd.DataFrame, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)
    return path


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    today = date.today()
    parser.add_argument("--start", type=date.fromisoformat, default=today - timedelta(days=7))
    parser.add_argument("--end", type=date.fromisoformat, default=today - timedelta(days=1))
    parser.add_argument("--out-dir", type=Path, default=Path(__file__).parent / "data")
    args = parser.parse_args(argv)

    if args.start > args.end:
        parser.error("--start must be on or before --end")

    payload = fetch_observations(args.start, args.end)
    df = to_rows(payload)

    if df.empty:
        print(f"No observations between {args.start} and {args.end} "
              "(weekend or holiday?). Nothing to save.")
        return

    out = save_parquet(df, args.out_dir / f"rates_{args.start}_{args.end}.parquet")
    print(f"Saved {len(df)} rows to {out}")


if __name__ == "__main__":
    main()
