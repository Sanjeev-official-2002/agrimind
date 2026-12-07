import duckdb
import pandas as pd

con = duckdb.connect("agri.duckdb", read_only=True)
df = con.sql("""
  SELECT DATE_TRUNC('month', f.price_date) AS month,
         c.commodity_name AS commodity, l.state, l.market,
         AVG(f.modal_price) AS price
  FROM fact_prices f
  JOIN dim_commodity c USING (commodity_id)
  JOIN dim_location l USING (location_id)
  WHERE NOT f.is_outlier
  GROUP BY 1, 2, 3, 4""").df()
df["month"] = pd.to_datetime(df["month"])

tot = df.groupby(["commodity", "state"])["month"].nunique().rename("tot").reset_index()
act = (df.groupby(["commodity", "state", "market"])["month"].nunique()
         .rename("active").reset_index().merge(tot, on=["commodity", "state"]))

# Use >= 80% threshold per series, falling back to >= 60% if a series has < 4 stable markets
stable_parts = []
thresholds_used = {}
for (com, st), grp in act.groupby(["commodity", "state"]):
    sub80 = grp[grp["active"] / grp["tot"] >= 0.8]
    if len(sub80) >= 4:
        stable_parts.append(sub80[["commodity", "state", "market"]])
        thresholds_used[(com, st)] = "80%"
    else:
        sub60 = grp[grp["active"] / grp["tot"] >= 0.6]
        stable_parts.append(sub60[["commodity", "state", "market"]])
        thresholds_used[(com, st)] = f"60% (only {len(sub80)} at 80%)"

stable = pd.concat(stable_parts, ignore_index=True)
panel = df.merge(stable, on=["commodity", "state", "market"])
series = (panel.groupby(["commodity", "state", "month"])["price"].mean()
               .reset_index())

def get_series(commodity: str, state: str) -> pd.Series:
    s = series[(series.commodity == commodity) & (series.state == state)]
    s = s.set_index("month")["price"].asfreq("MS")
    return s.interpolate(limit=2)

if __name__ == "__main__":
    counts = stable.groupby(["commodity", "state"]).size().rename("stable_markets").reset_index()
    counts["threshold"] = counts.apply(lambda r: thresholds_used[(r.commodity, r.state)], axis=1)
    print("=== STABLE PANEL MARKET COUNTS ===")
    print(counts.to_string(index=False))
