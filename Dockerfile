FROM python:3.13-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY extract.py .

# Parquet files land here; mount a host folder to keep them.
VOLUME ["/app/data"]

ENTRYPOINT ["python", "extract.py"]
