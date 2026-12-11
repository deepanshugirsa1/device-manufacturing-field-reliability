"""Streamlit reliability panel over the published marts."""
import duckdb
import pandas as pd
import streamlit as st

DB = "warehouse.duckdb"

st.set_page_config(page_title="Device Reliability", layout="wide")
st.title("Manufacturing-to-Field Device Reliability")

con = duckdb.connect(DB, read_only=True)

lot = con.execute(
    "select lot_code, devices, returns, round(return_rate*100,2) as return_rate_pct, "
    "round(pct_of_total_returns,1) as pct_of_total_returns, return_rank "
    "from main.mart_lot_reliability order by return_rank"
).df()
station = con.execute(
    "select build_station, devices, returns, round(return_rate*100,2) as return_rate_pct "
    "from main.mart_station_reliability order by return_rate_pct desc"
).df()

c1, c2, c3 = st.columns(3)
c1.metric("Devices", f"{int(lot.devices.sum()):,}")
c2.metric("Returns (90d)", f"{int(lot.returns.sum()):,}")
c3.metric("Top-3 lot share of returns", f"{lot.head(3).pct_of_total_returns.sum():.1f}%")

st.subheader("Return share by production lot")
st.bar_chart(lot.set_index("lot_code")["pct_of_total_returns"])

st.subheader("Top contributing lots")
st.dataframe(lot.head(10), use_container_width=True)

st.subheader("Return rate by build station")
st.dataframe(station, use_container_width=True)

con.close()
