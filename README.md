# Bank of Canada rates pipeline

A daily pipeline of Bank of Canada exchange rates and the policy interest rate, from API to dashboard.

Data comes from the Bank of Canada [Valet API](https://www.bankofcanada.ca/valet/docs):

| Series     | Meaning                                  |
|------------|------------------------------------------|
| `FXUSDCAD` | USD/CAD daily exchange rate              |
| `V39079`   | Target for the overnight rate (policy rate) |

## Extract

`extract.py` fetches observations for a date range, flattens them to one row per
`obs_date, series, value`, and writes one Parquet file per day to
`data/raw/rates_YYYY-MM-DD.parquet` (`obs_date` is stored as a DATE).

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt     # Windows (use .venv/bin on macOS/Linux)
.venv/Scripts/python extract.py                   # last 7 days
.venv/Scripts/python extract.py --start 2026-11-23 --end 2026-11-29
```

A range with no observations (weekends, holidays) prints a note and exits cleanly.
Network or HTTP errors stop the run instead of producing a half-empty file.

## Docker

```bash
docker build -t boc-extract .
docker run --rm -v "$PWD/data:/app/data" boc-extract --start 2026-11-23 --end 2026-11-29
```

## Load into BigQuery

Uses a free [BigQuery sandbox](https://cloud.google.com/bigquery/docs/sandbox) project and the
[Google Cloud CLI](https://cloud.google.com/sdk/docs/install) (`gcloud auth login` first).

```powershell
.\load_to_bigquery.ps1 -ProjectId <your-project-id>
```

This creates the `raw` dataset and the table `raw.boc_observations`, partitioned by day on
`obs_date`, then loads each file into its own day partition with `--replace`. Re-loading a day
overwrites it instead of adding duplicate rows. The single-file version of the command is:

```bash
bq load --source_format=PARQUET --time_partitioning_field=obs_date \
  raw.boc_observations data/raw/rates_2026-11-27.parquet
```

Sandbox note: tables and partitions in a sandbox expire after 60 days unless you upgrade.

## Target model

See [docs/target_model.md](docs/target_model.md) for the facts, dimensions and the grain of each.

## Tests

```bash
pytest
```

CI (GitHub Actions) runs the tests and also builds the Docker image and runs the extract inside it,
uploading the Parquet files as a build artifact.
