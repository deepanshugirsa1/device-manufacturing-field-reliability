import duckdb, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
con=duckdb.connect("warehouse.duckdb", read_only=True)
rows=con.execute("select lot_code, pct_of_total_returns, return_rank from main.mart_lot_reliability order by pct_of_total_returns desc").fetchall()
labels=[r[0] for r in rows]; vals=[r[1] for r in rows]; rank=[r[2] for r in rows]
colors=["#c0392b" if rk<=3 else "#95a5a6" for rk in rank]
plt.figure(figsize=(11,3.6))
plt.bar(range(len(vals)), vals, color=colors)
plt.ylabel("% of 90-day field returns")
plt.title("Return concentration by production lot — top 3 of 42 lots drive 60.8% of returns")
plt.xticks([]); plt.tight_layout()
plt.savefig("docs/lot_return_share.png", dpi=150)
print("chart written")
