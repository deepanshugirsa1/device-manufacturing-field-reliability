"""Load the generated parquet sources into the local DuckDB warehouse that dbt
reads from (the default engine). Snowflake users load the same parquet with
COPY INTO instead; see README."""
import argparse
import duckdb

RAW = ["mes_build", "eol_test", "field_telemetry", "rma_returns", "firmware_ota"]


def main(db, data):
    con = duckdb.connect(db)
    con.execute("CREATE SCHEMA IF NOT EXISTS raw;")
    for t in RAW:
        con.execute(f"CREATE OR REPLACE TABLE raw.{t} AS SELECT * FROM '{data}/{t}.parquet';")
        n = con.execute(f"SELECT count(*) FROM raw.{t}").fetchone()[0]
        print(f"loaded raw.{t}: {n:,} rows")
    con.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="warehouse.duckdb")
    ap.add_argument("--data", default="data")
    a = ap.parse_args()
    main(a.db, a.data)
