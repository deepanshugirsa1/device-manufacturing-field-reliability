"""End-to-end assertions on the generator and the published marts.

Run after `make up` (generate -> load -> dbt build -> analyze). These lock the
reliability signal the warehouse exists to surface, so a regression fails CI.
"""
import os
import duckdb
import pytest

import generate_data as gen

DB = os.environ.get("WAREHOUSE_DB", "warehouse.duckdb")


def test_generator_is_deterministic(tmp_path):
    a = gen.generate(2000, str(tmp_path / "a"))
    b = gen.generate(2000, str(tmp_path / "b"))
    assert a == b  # same seed -> identical summary stats


def test_generator_counts(tmp_path):
    stats = gen.generate(3000, str(tmp_path / "c"))
    assert stats["serials"] == 3000
    # ~178 events/serial on average
    assert 170 * 3000 < stats["telemetry_events"] < 186 * 3000


@pytest.fixture(scope="module")
def con():
    if not os.path.exists(DB):
        pytest.skip("warehouse.duckdb not built; run `make up` first")
    c = duckdb.connect(DB, read_only=True)
    yield c
    c.close()


def test_device_grain_is_unique(con):
    dup = con.execute(
        "select count(*) from (select serial_id from main.mart_device_reliability "
        "group by serial_id having count(*) > 1)"
    ).fetchone()[0]
    assert dup == 0


def test_top3_lots_are_the_engineered_bad_lots(con):
    top3 = [
        r[0]
        for r in con.execute(
            "select lot_code from main.mart_lot_reliability order by return_rank limit 3"
        ).fetchall()
    ]
    expected = {f"LOT-{l:03d}" for l in gen.BAD_LOTS}
    assert set(top3) == expected


def test_top3_lot_concentration(con):
    share = con.execute(
        "select sum(pct_of_total_returns) from main.mart_lot_reliability where return_rank <= 3"
    ).fetchone()[0]
    assert 55.0 <= share <= 67.0  # engineered ~61%


def test_fault_signature_is_predictive(con):
    ret, healthy = con.execute(
        "select avg(case when is_returned=1 then fault_count end), "
        "avg(case when is_returned=0 then fault_count end) from main.mart_device_reliability"
    ).fetchone()
    assert ret > 2.0 * healthy  # returned devices emit markedly more faults
