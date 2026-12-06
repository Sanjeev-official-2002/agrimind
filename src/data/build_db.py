import glob
import json
import duckdb
import pandas as pd

prices = pd.read_parquet("data/processed/prices_clean.parquet")
dcol = "price_date" if "price_date" in prices.columns else "date"
prices["price_date"] = pd.to_datetime(prices[dcol]).dt.strftime("%Y-%m-%d")

arr_files = glob.glob("data/raw/arrivals/*.csv")
if arr_files:
    arr = pd.concat((pd.read_csv(f) for f in arr_files), ignore_index=True)
    arr["price_date"] = pd.to_datetime(arr["date"]).dt.strftime("%Y-%m-%d")
    arr = arr.groupby(["price_date", "state_name", "district_name", "market_name", "commodity_name"], as_index=False)["arrival_qty"].mean()
    prices = prices.merge(arr, on=["price_date", "state_name", "district_name", "market_name", "commodity_name"], how="left")
else:
    prices["arrival_qty"] = None

rain = pd.read_csv("data/raw/rainfall/monthly_rainfall.csv")

con = duckdb.connect("agri.duckdb")

con.execute("DROP TABLE IF EXISTS fact_prices;")
con.execute("DROP TABLE IF EXISTS fact_rainfall;")
con.execute("DROP TABLE IF EXISTS dim_commodity;")
con.execute("DROP TABLE IF EXISTS dim_location;")

commodities = sorted(prices["commodity_name"].unique())
dim_com = pd.DataFrame({"commodity_id": range(1, len(commodities) + 1), "commodity_name": commodities})
con.execute("CREATE TABLE dim_commodity AS SELECT * FROM dim_com;")

locs = prices[["state_name", "district_name", "market_name"]].drop_duplicates().sort_values(["state_name", "district_name", "market_name"]).reset_index(drop=True)
locs["location_id"] = range(1, len(locs) + 1)
locs = locs.rename(columns={"state_name": "state", "district_name": "district", "market_name": "market"})
dim_loc = locs[["location_id", "state", "district", "market"]]
con.execute("CREATE TABLE dim_location AS SELECT * FROM dim_loc;")

fact = prices.merge(dim_com, on="commodity_name").merge(
    dim_loc, left_on=["state_name", "district_name", "market_name"], right_on=["state", "district", "market"]
)
if "is_outlier" not in fact.columns:
    fact["is_outlier"] = False

fact_out = fact[[
    "price_date", "location_id", "commodity_id", "variety", "grade",
    "min_price", "max_price", "modal_price", "arrival_qty", "is_outlier"
]]
con.execute("CREATE TABLE fact_prices AS SELECT * FROM fact_out;")
con.execute("CREATE TABLE fact_rainfall AS SELECT * FROM rain;")

print("=== DuckDB Tables & Row Counts ===")
print(con.sql("""
    SELECT 'dim_commodity' AS table_name, COUNT(*) AS rows FROM dim_commodity UNION ALL
    SELECT 'dim_location', COUNT(*) FROM dim_location UNION ALL
    SELECT 'fact_prices', COUNT(*) FROM fact_prices UNION ALL
    SELECT 'fact_rainfall', COUNT(*) FROM fact_rainfall
""").df())

print("\n=== Sample Rainfall + Price + Arrival Join ===")
print(con.sql("""
    SELECT c.commodity_name, l.state,
           COUNT(*) AS rows,
           ROUND(AVG(f.modal_price), 1) AS avg_price,
           ROUND(AVG(f.arrival_qty), 1) AS avg_arrival_qty,
           ROUND(AVG(r.rain_mm), 1) AS avg_monthly_rain_mm
    FROM fact_prices f
    JOIN dim_commodity c USING (commodity_id)
    JOIN dim_location l USING (location_id)
    LEFT JOIN fact_rainfall r
      ON l.state = r.state
     AND EXTRACT(year FROM CAST(f.price_date AS DATE)) = r.year
     AND EXTRACT(month FROM CAST(f.price_date AS DATE)) = r.month
    GROUP BY 1, 2
    ORDER BY 1, 2
    LIMIT 10
""").df())

con.close()

with open("data/processed/quality_report.json", encoding="utf-8") as f:
    qr = json.load(f)

md = f"""# AgriMind Phase 1 — Data Quality Report

## 1. Price & Arrival Dataset Summary
- **Raw rows ingested:** {qr.get('rows_raw')}
- **Clean rows retained:** {qr.get('rows_clean')}
- **Date range:** {qr.get('date_min')} to {qr.get('date_max')}
- **Missing date/price rows dropped:** {qr.get('missing_date_or_price')}
- **Non-positive price rows dropped:** {qr.get('non_positive_price')}
- **Duplicate records removed:** {qr.get('duplicates_removed')}
- **Outliers flagged (`is_outlier = True`):** {qr.get('outliers_flagged')}
- **Min/Max price inversions fixed (`bad_minmax`):** {qr.get('bad_minmax')}

## 2. Database Schema (`agri.duckdb`)
- `dim_commodity`: 8 agricultural commodities (Banana, Groundnut, Maize, Onion, Potato, Rice, Tomato, Wheat)
- `dim_location`: State, district, and mandi hierarchy across 5 states (Maharashtra, Andhra Pradesh, Karnataka, Kerala, Tamil Nadu)
- `fact_prices`: Daily modal/min/max prices paired with mandi arrival quantities (`arrival_qty`)
- `fact_rainfall`: State-level monthly precipitation totals (`rain_mm`, 2019–2026) from Open-Meteo Historical Archive

## 3. Policy & Scheme Corpus (`data/docs/`)
- **18 verified PDFs** downloaded and indexed in `data/docs/sources.csv`.
"""
with open("reports/data_quality_report.md", "w", encoding="utf-8") as f:
    f.write(md)
print("\nWrote reports/data_quality_report.md")
