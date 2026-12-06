import duckdb
import pandas as pd

df = pd.read_parquet("data/processed/prices_clean.parquet")
df = df.rename(columns={"state_name": "state", "district_name": "district", "market_name": "market"})

com = df[["commodity_name"]].drop_duplicates().reset_index(drop=True)
com["commodity_id"] = com.index + 1

loc = df[["state", "district", "market"]].drop_duplicates().reset_index(drop=True)
loc["location_id"] = loc.index + 1

fact = df.merge(com, on="commodity_name").merge(loc, on=["state", "district", "market"])
fact = fact.rename(columns={"date": "price_date"})[
    ["price_date", "location_id", "commodity_id", "variety", "grade",
     "min_price", "max_price", "modal_price", "is_outlier"]
]

con = duckdb.connect("agri.duckdb")
for name, frame in [("com", com), ("loc", loc), ("fact", fact)]:
    con.register(name, frame)

con.execute("CREATE OR REPLACE TABLE dim_commodity AS SELECT * FROM com")
con.execute("CREATE OR REPLACE TABLE dim_location AS SELECT * FROM loc")
con.execute("CREATE OR REPLACE TABLE fact_prices AS SELECT * FROM fact")

print(con.execute("SELECT COUNT(*) FROM fact_prices").fetchone())
print(con.execute("""
  SELECT c.commodity_name, l.state, ROUND(AVG(f.modal_price), 0) AS avg_price
  FROM fact_prices f
  JOIN dim_commodity c USING (commodity_id)
  JOIN dim_location l USING (location_id)
  GROUP BY 1, 2 ORDER BY 1, 2 LIMIT 10
""").df())
