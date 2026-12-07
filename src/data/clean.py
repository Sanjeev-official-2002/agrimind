import glob
import json
import os
import numpy as np
import pandas as pd

os.makedirs("data/processed", exist_ok=True)

files = sorted(glob.glob("data/raw/prices/*.csv"))
assert len(files) > 0, "No CSV files found in data/raw/prices/"

df = pd.concat((pd.read_csv(f) for f in files), ignore_index=True)

# Guardrails: refuse synthetic or uniform row-count files
assert df["market_name"].nunique() > 50, f"Too few markets ({df['market_name'].nunique()}), is this real Agmarknet data?"
assert df.groupby(["commodity_name", "state_name"]).size().nunique() > 1, "Identical row counts across commodity-state pairs, suspicious"
if df["commodity_name"].nunique() > 1:
    assert df.groupby("commodity_name").size().nunique() > 1, "Identical row counts per commodity, suspicious"

rows_raw = len(df)
df["price_date"] = pd.to_datetime(df["date"], errors="coerce")
missing_dp = int(df["price_date"].isna().sum() + df["modal_price"].isna().sum())
df = df.dropna(subset=["price_date", "modal_price"]).copy()

non_pos = int((df["modal_price"] <= 0).sum())
df = df[df["modal_price"] > 0].copy()

bad_minmax = int(((df["min_price"] > df["max_price"]) & df["min_price"].notna() & df["max_price"].notna()).sum())
swap_mask = (df["min_price"] > df["max_price"]) & df["min_price"].notna() & df["max_price"].notna()
df.loc[swap_mask, ["min_price", "max_price"]] = df.loc[swap_mask, ["max_price", "min_price"]].values

before_dedup = len(df)
df = df.drop_duplicates(subset=["price_date", "state_name", "district_name", "market_name", "commodity_name", "variety", "grade"]).copy()
dups_removed = before_dedup - len(df)

# Flag statistical outliers (> 6 MAD from commodity median)
med = df.groupby("commodity_name")["modal_price"].transform("median")
mad = df.groupby("commodity_name")["modal_price"].transform(lambda s: np.median(np.abs(s - np.median(s))))
df["is_outlier"] = (np.abs(df["modal_price"] - med) > 6 * mad.replace(0, np.nan)).fillna(False)

df["price_date"] = df["price_date"].dt.strftime("%Y-%m-%d")
df.to_parquet("data/processed/prices_clean.parquet", index=False)

report = {
    "rows_raw": rows_raw,
    "rows_clean": len(df),
    "distinct_markets": int(df["market_name"].nunique()),
    "distinct_districts": int(df["district_name"].nunique()),
    "date_min": str(df["price_date"].min()),
    "date_max": str(df["price_date"].max()),
    "missing_date_or_price": missing_dp,
    "non_positive_price": non_pos,
    "duplicates_removed": dups_removed,
    "outliers_flagged": int(df["is_outlier"].sum()),
    "bad_minmax": bad_minmax,
}
with open("data/processed/quality_report.json", "w", encoding="utf-8") as f:
    json.dump(report, f, indent=2)

print(json.dumps(report, indent=2))
