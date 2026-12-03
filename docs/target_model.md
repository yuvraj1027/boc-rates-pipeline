# Target model

From the raw table to a small star schema a dashboard can query.

```
raw.boc_observations   (as loaded: one row per series per observation date)
        │
        ▼
staging.stg_boc_observations   (typed, deduplicated, labelled)
        │
        ▼
marts:  dim_date, dim_series, fct_fx_rate_daily, fct_policy_rate_daily
```

## Grain first

| Table | Kind | Grain (one row per…) | Key |
|---|---|---|---|
| `raw.boc_observations` | raw | series × observation date, as published | `obs_date, series` |
| `dim_date` | dimension | calendar day | `date_key` (DATE) |
| `dim_series` | dimension | Valet series | `series_id` |
| `fct_fx_rate_daily` | fact | currency pair × **business day** the Bank published a rate | `date_key, series_id` |
| `fct_policy_rate_daily` | fact (daily snapshot) | **calendar day**, the rate in effect that day | `date_key` |

Why the two facts have different grains:

- **FX rates** only exist on days the Bank publishes (no weekends or holidays). Inventing a
  weekend USD/CAD rate would be made-up data, so the fact keeps only published days.
  A dashboard that wants a continuous line can join to `dim_date` and carry the last value forward.
- **The policy rate** is a level that stays in effect until the Bank changes it, so it has a
  real value every calendar day. Filling it forward to every day makes it easy to join to any date.

## Dimensions

**`dim_date`**: one row per calendar day
- `date_key` DATE, `year`, `quarter`, `month`, `month_name`, `iso_week`, `day_of_week`
- `is_weekend` BOOL
- `is_boc_business_day` BOOL: true when the Bank published an FX rate that day

**`dim_series`**: one row per Valet series
- `series_id` (`FXUSDCAD`, `V39079`)
- `label`, `description`: from the `seriesDetail` block of the Valet response
- `measure_type`: `fx_rate` or `policy_rate`
- `base_currency`, `quote_currency`: `USD`, `CAD` for FX series; null for the policy rate
- `unit`: `CAD per 1 USD` or `percent`

## Facts

**`fct_fx_rate_daily`**: currency pair × business day
- `date_key` → `dim_date`, `series_id` → `dim_series`
- `rate` FLOAT64: CAD per 1 unit of the base currency
- `rate_change_1d` FLOAT64: change from the previous business day
- `rate_change_pct_1d` FLOAT64

**`fct_policy_rate_daily`**: calendar day (daily snapshot)
- `date_key` → `dim_date`
- `policy_rate_pct` FLOAT64: target for the overnight rate in effect that day
- `is_change_day` BOOL: true on the first day a new rate is in effect
- `change_bps` INT64: size of the change in basis points on a change day, else 0

## Diagram

```mermaid
erDiagram
    dim_date ||--o{ fct_fx_rate_daily : "date_key"
    dim_series ||--o{ fct_fx_rate_daily : "series_id"
    dim_date ||--|| fct_policy_rate_daily : "date_key"

    dim_date {
        DATE date_key PK
        INT64 year
        INT64 month
        BOOL is_weekend
        BOOL is_boc_business_day
    }
    dim_series {
        STRING series_id PK
        STRING label
        STRING measure_type
        STRING base_currency
        STRING quote_currency
    }
    fct_fx_rate_daily {
        DATE date_key FK
        STRING series_id FK
        FLOAT64 rate
        FLOAT64 rate_change_1d
    }
    fct_policy_rate_daily {
        DATE date_key FK
        FLOAT64 policy_rate_pct
        BOOL is_change_day
        INT64 change_bps
    }
```

## Questions the model should answer

- What was USD/CAD on a given day, and how did it move this week or month?
- What was the policy rate on any date, and when did it last change?
- How did USD/CAD behave in the days around a policy rate change?

## Adding currencies later

Adding e.g. `FXEURCAD` is a new row in `dim_series` and more rows in `fct_fx_rate_daily`,
with no schema change. That's why the FX fact is keyed by series, not one column per currency.
