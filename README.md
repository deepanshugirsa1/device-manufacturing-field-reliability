# Manufacturing-to-Field Device Reliability Warehouse

A data-engineering project that connects **how a consumer device was built** to
**how it behaved and failed in the field** — the join that turns manufacturing and
telemetry data into reliability intelligence.

It integrates five heterogeneous sources (MES build records, end-of-line test,
field telemetry, RMA/returns, firmware OTA) into a dbt warehouse and surfaces which
production conditions drive downstream field failures.

![Return concentration by production lot](docs/lot_return_share.png)

> **Headline result (reproducible from seed 42, full scale):** joining build lot,
> station, and end-of-line results to 90-day field returns isolates **3 of 42
> production lots that drive 60.8% of all returns**, and shows that returned devices
> emit **4.0× more fault telemetry** than healthy ones before they come back.

## What it does

- **Integrates heterogeneous sources** at the device-serial grain: MES build
  records, end-of-line functional test, field telemetry, RMA/returns, and firmware
  OTA events.
- **Builds a reusable reliability data model** — `staging → intermediate → marts` in
  dbt — ending in `mart_device_reliability` (one row per serial) and the
  lot/station reliability marts built on top of it.
- **Surfaces the manufacturing → field-failure signal**: ranks lots by their share
  of field returns, computes per-station return rates, and quantifies the telemetry
  fault signature that precedes a return.
- **Enforces reliability as code**: dbt schema tests (not_null, unique,
  accepted_values, relationships), singular tests (lot shares sum to 100%, return
  rate bounds, top-3 concentration guardrail), and pytest assertions — all run in CI.

## Verified numbers (full scale, `make up`)

| Metric | Value |
|---|---|
| Device serials | **180,000** |
| Telemetry events | **~32.0M** (32,038,922) |
| Sources integrated | **5** |
| Production lots | 42 |
| 90-day field returns | 5,024 (2.8% overall) |
| **Top-3 lots' share of returns** | **60.8%** (LOT-007, LOT-033, LOT-019) |
| **Fault signature** (returned vs healthy avg faults) | **4.0×** (10.6 vs 2.7) |
| Worst build station | ST-06 at **3.26%** vs 2.79% line average |

Every number above is written by `analysis/reliability_report.py` into
[`artifacts/reliability_report.json`](artifacts/reliability_report.json) from the
published marts — nothing is hand-entered.

## Architecture

```
MES build ─┐
EOL test  ─┤
telemetry ─┼─► raw.*  ─►  staging (views)  ─►  intermediate (views)  ─►  marts (tables)
RMA       ─┤                stg_*                int_device_build_profile   mart_device_reliability
firmware  ─┘                                     int_device_field_health    mart_lot_reliability
                                                 int_device_returns         mart_station_reliability
```

The core join lives in `mart_device_reliability`: build profile (lot, station, EOL
result, firmware) ⋈ field health (telemetry event/fault counts, uptime) ⋈ returns
(90-day RMA), keyed on device serial.

## Engines

- **Default: DuckDB.** The whole project runs locally and in CI with no warehouse
  account.
- **Snowflake-ready.** The same dbt models run unchanged against Snowflake — set the
  `SNOWFLAKE_*` env vars and run `dbt build --target snowflake`. Load the generated
  parquet with `COPY INTO` (the DuckDB loader in `pipeline/` shows the table shapes).

## Run it

```bash
pip install -r requirements.txt

# Full run: 180k serials / ~32M telemetry events
make up           # generate -> load -> dbt build (+ tests) -> reliability report

# Fast path (what CI runs): ~6k serials
make ci

# Interactive reliability panel
make app          # streamlit
```

## CI

`.github/workflows/ci.yml` runs on every push and PR: generates data, loads the
warehouse, runs `dbt build` (models + all tests), runs pytest, produces the
reliability report, and uploads it as a build artifact. The **top-3 concentration
guardrail** fails the build if the manufacturing → return signal regresses.

## Reproducibility & honesty

- Data is **synthetic** but deterministic (`SEED = 42`); the generator is in the
  repo and every headline number recomputes exactly.
- The lot-concentration relationship is **scale-invariant** — CI (6k serials) and a
  full run (180k) produce the same signal — so the CI test guards the real result.
- DuckDB is the engine that runs; the Snowflake target is provided and model-compatible.

## Layout

```
generate_data.py            deterministic 5-source generator
pipeline/load_duckdb.py     parquet -> DuckDB warehouse
models/staging|intermediate|marts   dbt models
tests/*.sql                 dbt singular tests (concentration guardrail, bounds, shares)
tests/test_pipeline.py      pytest: determinism, counts, outcome, fault signal
analysis/reliability_report.py   writes artifacts/reliability_report.json
app/streamlit_app.py        reliability panel
.github/workflows/ci.yml    generate -> load -> dbt build -> pytest -> report
```
