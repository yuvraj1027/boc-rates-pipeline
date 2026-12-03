<#
Load data/raw/rates_YYYY-MM-DD.parquet files into BigQuery: raw.boc_observations,
partitioned by day on obs_date.

Each file is loaded into its own day partition with --replace, so re-running
for a day overwrites that day instead of adding duplicate rows.

Needs the Google Cloud CLI (gcloud + bq), signed in with `gcloud auth login`.

Usage:
    .\load_to_bigquery.ps1 -ProjectId my-sandbox-project
    .\load_to_bigquery.ps1 -ProjectId my-sandbox-project -Files data\raw\rates_2026-11-27.parquet
#>
param(
    [Parameter(Mandatory = $true)][string]$ProjectId,
    [string]$Dataset = "raw",
    [string]$Table = "boc_observations",
    [string]$Location = "US",
    [string[]]$Files = @(Get-ChildItem -Path "$PSScriptRoot\data\raw\rates_*.parquet" | ForEach-Object FullName)
)

$ErrorActionPreference = "Stop"

# bq writes warnings and progress to stderr. Under "Stop", Windows PowerShell 5.1
# turns any redirected native stderr line into a terminating error, so bq calls
# run under "Continue" and success is judged by the exit code alone.
function Invoke-Bq {
    $saved = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try { & bq --project_id=$ProjectId --location=$Location @args }
    finally { $ErrorActionPreference = $saved }
    if ($LASTEXITCODE -ne 0) { throw "bq $($args -join ' ') failed (exit $LASTEXITCODE)" }
}

# True if `bq show` finds the dataset/table (a missing one exits non-zero).
function Test-BqExists([string]$Ref) {
    $saved = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try { & bq --project_id=$ProjectId show $Ref *> $null; return ($LASTEXITCODE -eq 0) }
    finally { $ErrorActionPreference = $saved }
}

if (-not $Files) { throw "No Parquet files found in data\raw. Run extract.py first." }

# Create the dataset and the partitioned table once.
if (-not (Test-BqExists $Dataset)) {
    Write-Host "Creating dataset $Dataset"
    Invoke-Bq mk --dataset "$($ProjectId):$($Dataset)"
}

if (-not (Test-BqExists "$($Dataset).$($Table)")) {
    Write-Host "Creating partitioned table $Dataset.$Table"
    Invoke-Bq mk --table `
        --time_partitioning_type=DAY `
        --time_partitioning_field=obs_date `
        --description "Bank of Canada Valet observations, one row per series per day" `
        "$($Dataset).$($Table)" `
        "obs_date:DATE,series:STRING,value:FLOAT"
}

foreach ($file in $Files) {
    if ((Split-Path $file -Leaf) -notmatch '^rates_(\d{4})-(\d{2})-(\d{2})\.parquet$') {
        Write-Warning "Skipping $file (name is not rates_YYYY-MM-DD.parquet)"
        continue
    }
    $partition = "$($Matches[1])$($Matches[2])$($Matches[3])"
    # Table name with a partition decorator, e.g. raw.boc_observations$20261127
    $target = "$($Dataset).$($Table)`$$partition"
    Write-Host "Loading $(Split-Path $file -Leaf) -> $target"
    Invoke-Bq load --source_format=PARQUET --replace `
        --time_partitioning_type=DAY --time_partitioning_field=obs_date `
        $target $file
}

Write-Host "Done. Check it with:"
Write-Host "  bq --project_id=$ProjectId query --use_legacy_sql=false 'SELECT obs_date, series, value FROM $Dataset.$Table ORDER BY obs_date, series'"
