"""Read the published marts and write artifacts/reliability_report.json -- the
reproducible source for every headline number quoted in the README and resume."""
import argparse
import json
import os
import duckdb


def main(db, out):
    con = duckdb.connect(db, read_only=True)

    serials = con.execute("select count(*) from main.mart_device_reliability").fetchone()[0]
    events = con.execute("select sum(event_count) from main.mart_device_reliability").fetchone()[0]
    total_returns = con.execute(
        "select sum(is_returned) from main.mart_device_reliability"
    ).fetchone()[0]
    overall_rate = total_returns / serials if serials else 0

    n_lots = con.execute("select count(*) from main.mart_lot_reliability").fetchone()[0]
    top3 = con.execute(
        """
        select lot_code, returns, round(pct_of_total_returns, 1) as pct, round(return_rate, 4) as rate
        from main.mart_lot_reliability order by return_rank limit 3
        """
    ).fetchall()
    top3_share = con.execute(
        "select round(sum(pct_of_total_returns),1) from main.mart_lot_reliability where return_rank <= 3"
    ).fetchone()[0]

    # Fault signature: do returned devices emit more faults before returning?
    fault = con.execute(
        """
        select
          avg(case when is_returned=1 then fault_count end) as ret,
          avg(case when is_returned=0 then fault_count end) as healthy
        from main.mart_device_reliability
        """
    ).fetchone()
    fault_ratio = (fault[0] / fault[1]) if fault[1] else None

    worst_station = con.execute(
        "select build_station, round(return_rate,4) from main.mart_station_reliability order by return_rate desc limit 1"
    ).fetchone()
    avg_station = con.execute(
        "select round(avg(return_rate),4) from main.mart_station_reliability"
    ).fetchone()[0]

    report = {
        "scale": {
            "serials": int(serials),
            "telemetry_events": int(events),
            "sources_integrated": 5,
            "lots": int(n_lots),
        },
        "returns": {
            "total_returns": int(total_returns),
            "overall_return_rate": round(overall_rate, 4),
        },
        "lot_concentration": {
            "top3_share_pct": float(top3_share),
            "top3": [
                {"lot_code": r[0], "returns": int(r[1]), "pct_of_total": r[2], "return_rate": r[3]}
                for r in top3
            ],
        },
        "fault_signature": {
            "avg_fault_returned": round(fault[0], 2) if fault[0] else None,
            "avg_fault_healthy": round(fault[1], 2) if fault[1] else None,
            "ratio": round(fault_ratio, 2) if fault_ratio else None,
        },
        "worst_build_station": {
            "station": worst_station[0],
            "return_rate": worst_station[1],
            "line_avg_return_rate": avg_station,
        },
    }
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w") as f:
        json.dump(report, f, indent=2)
    print(json.dumps(report, indent=2))
    con.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="warehouse.duckdb")
    ap.add_argument("--out", default="artifacts/reliability_report.json")
    a = ap.parse_args()
    main(a.db, a.out)
