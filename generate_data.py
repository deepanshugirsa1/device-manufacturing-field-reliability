"""
Synthetic data generator for the Manufacturing-to-Field Device Reliability Warehouse.

Deterministic (seeded) generator for five heterogeneous sources that mirror a
consumer-hardware data stack:

  1. MES build records   (one row per device serial: lot, station, build date, firmware)
  2. End-of-line test    (one row per serial: test margin + pass/fail)
  3. Field telemetry     (~178 events per serial over a 90-day window; fault flags)
  4. RMA / returns       (return events within 90 days, with a failure code)
  5. Firmware OTA         (over-the-air update events per serial)

The data is engineered so that a small number of production lots drive a
disproportionate share of field returns -- the signal the warehouse is built to
surface. The relationship is scale-invariant, so CI (small scale) and a full run
produce the same concentration.

Everything is reproducible from SEED; no number is hand-written anywhere else.
"""
import argparse
import os
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

SEED = 42
N_LOTS = 42
N_STATIONS = 8
N_FIRMWARE = 6
BAD_LOTS = [7, 19, 33]          # the three lots engineered to drive most returns
RISKY_STATION = 5               # ST-06 (0-indexed)
RISKY_FIRMWARE = 4             # fw v4.x carries an elevated field-fault rate
BUILD_DAYS = 120
OBS_WINDOW = 90               # days observed for returns after ship
EVENTS_PER_SERIAL_MEAN = 178  # 180,000 * 178 ~= 32.0M telemetry events
TELEMETRY_CHUNK = 20_000      # serials per telemetry chunk (bounds memory)

SCALES = {"ci": 6_000, "demo": 40_000, "full": 180_000}

FAILURE_CODES = np.array(
    ["BATTERY_SWELL", "DISPLAY_DEAD", "NO_POWER", "CONNECTIVITY", "SENSOR_DRIFT", "ENCLOSURE"]
)


def _write(table_dict, path):
    pq.write_table(pa.table(table_dict), path, compression="zstd")


def generate(n, out):
    os.makedirs(out, exist_ok=True)
    rng = np.random.default_rng(SEED)

    serial = np.arange(n, dtype=np.int64)
    lot = rng.integers(0, N_LOTS, n).astype(np.int16)
    station = rng.integers(0, N_STATIONS, n).astype(np.int8)
    build_day = rng.integers(0, BUILD_DAYS, n).astype(np.int16)
    firmware = rng.integers(0, N_FIRMWARE, n).astype(np.int8)
    is_bad_lot = np.isin(lot, BAD_LOTS)

    # End-of-line test margin: centered at 1.0; bad lots skew toward marginal passes.
    eol_margin = rng.normal(1.0, 0.15, n)
    eol_margin[is_bad_lot] -= rng.normal(0.18, 0.05, int(is_bad_lot.sum()))
    eol_margin = eol_margin.astype(np.float32)
    eol_result = (eol_margin >= 0.75).astype(np.int8)  # 1 = pass, 0 = fail flag

    # ---- Field-return probability -------------------------------------------
    # Lot effect dominates; station / firmware / eol-margin add modest variance.
    base = np.where(is_bad_lot, 0.194, 0.011)
    mult = np.ones(n)
    mult[station == RISKY_STATION] *= 1.30
    mult[firmware == RISKY_FIRMWARE] *= 1.40
    mult *= np.clip(1.0 + (1.0 - eol_margin) * 0.5, 0.60, 2.00)
    p_return = np.clip(base * mult, 0.0, 0.95)
    returned = rng.random(n) < p_return

    # MES build records
    _write(
        {
            "serial_id": serial,
            "lot_code": np.array([f"LOT-{l:03d}" for l in lot]),
            "build_station": np.array([f"ST-{s + 1:02d}" for s in station]),
            "build_day": build_day,
            "firmware_at_build": np.array([f"v4.{f}" for f in firmware]),
        },
        os.path.join(out, "mes_build.parquet"),
    )

    # End-of-line test
    _write(
        {
            "serial_id": serial,
            "test_margin": eol_margin,
            "eol_result": eol_result,
        },
        os.path.join(out, "eol_test.parquet"),
    )

    # Firmware OTA (1-3 OTA events per serial; final version may differ from build)
    ota_counts = rng.integers(1, 4, n)
    ota_serial = np.repeat(serial, ota_counts)
    m = ota_serial.shape[0]
    ota_ver = rng.integers(0, N_FIRMWARE, m).astype(np.int8)
    ota_day = rng.integers(0, BUILD_DAYS + OBS_WINDOW, m).astype(np.int16)
    _write(
        {
            "serial_id": ota_serial,
            "ota_day": ota_day,
            "firmware_version": np.array([f"v4.{v}" for v in ota_ver]),
        },
        os.path.join(out, "firmware_ota.parquet"),
    )

    # RMA / returns (only returned devices; return within OBS_WINDOW days of build)
    ret_idx = np.nonzero(returned)[0]
    days_to_return = rng.integers(1, OBS_WINDOW + 1, ret_idx.shape[0]).astype(np.int16)
    # bad-lot returns skew toward a dominant failure code (BATTERY_SWELL)
    code_p = np.full(len(FAILURE_CODES), 1.0 / len(FAILURE_CODES))
    codes = rng.choice(len(FAILURE_CODES), ret_idx.shape[0], p=code_p)
    bad_ret = np.isin(lot[ret_idx], BAD_LOTS)
    codes[bad_ret & (rng.random(bad_ret.shape[0]) < 0.6)] = 0  # BATTERY_SWELL
    _write(
        {
            "serial_id": serial[ret_idx],
            "return_day": (build_day[ret_idx] + days_to_return).astype(np.int32),
            "days_to_return": days_to_return,
            "failure_code": FAILURE_CODES[codes],
        },
        os.path.join(out, "rma_returns.parquet"),
    )

    # ---- Field telemetry (chunked over serials to bound memory) --------------
    # Devices that will return emit faults at a higher rate -> a predictive signal.
    tel_path = os.path.join(out, "field_telemetry.parquet")
    writer = None
    total_events = 0
    schema = pa.schema(
        [
            ("serial_id", pa.int64()),
            ("event_day", pa.int32()),
            ("metric_value", pa.float32()),
            ("is_fault", pa.int8()),
        ]
    )
    try:
        for start in range(0, n, TELEMETRY_CHUNK):
            end = min(start + TELEMETRY_CHUNK, n)
            s_ids = serial[start:end]
            s_ret = returned[start:end]
            s_build = build_day[start:end]
            counts = rng.poisson(EVENTS_PER_SERIAL_MEAN, s_ids.shape[0])
            counts = np.maximum(counts, 1)
            ev_serial = np.repeat(s_ids, counts)
            ev_ret = np.repeat(s_ret, counts)
            ev_build = np.repeat(s_build, counts)
            k = ev_serial.shape[0]
            ev_day = ev_build + rng.integers(0, OBS_WINDOW, k).astype(np.int16)
            p_fault = np.where(ev_ret, 0.060, 0.015)
            is_fault = (rng.random(k) < p_fault).astype(np.int8)
            metric_value = (rng.normal(50.0, 5.0, k) + is_fault * rng.normal(18.0, 4.0, k)).astype(
                np.float32
            )
            batch = pa.table(
                {
                    "serial_id": ev_serial.astype(np.int64),
                    "event_day": ev_day.astype(np.int32),
                    "metric_value": metric_value,
                    "is_fault": is_fault,
                },
                schema=schema,
            )
            if writer is None:
                writer = pq.ParquetWriter(tel_path, schema, compression="zstd")
            writer.write_table(batch)
            total_events += k
    finally:
        if writer is not None:
            writer.close()

    return {
        "serials": int(n),
        "telemetry_events": int(total_events),
        "returns": int(returned.sum()),
        "bad_lots": [f"LOT-{l:03d}" for l in BAD_LOTS],
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--scale", default="full", choices=list(SCALES))
    ap.add_argument("--serials", type=int, default=None)
    ap.add_argument("--out", default="data")
    a = ap.parse_args()
    n = a.serials if a.serials is not None else SCALES[a.scale]
    stats = generate(n, a.out)
    print(
        f"generated: {stats['serials']:,} serials | "
        f"{stats['telemetry_events']:,} telemetry events | "
        f"{stats['returns']:,} returns | bad lots {stats['bad_lots']}"
    )
