# Bank of Canada rates pipeline

A daily pipeline of Bank of Canada exchange rates and the policy interest rate, from API to dashboard.

Data comes from the Bank of Canada [Valet API](https://www.bankofcanada.ca/valet/docs):

| Series     | Meaning                                  |
|------------|------------------------------------------|
| `FXUSDCAD` | USD/CAD daily exchange rate              |
| `V39079`   | Target for the overnight rate (policy rate) |

## Extract

`extract.py` fetches observations for a date range, flattens them to one row per
`date, series, value`, and writes a Parquet file to `data/`.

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

## Tests

```bash
pytest
```

CI (GitHub Actions) runs the tests and also builds the Docker image and runs the extract inside it,
uploading the Parquet file as a build artifact.
