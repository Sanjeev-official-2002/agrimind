import glob
import json
import pandas as pd

files = glob.glob("data/raw/prices/*.csv")
df = pd.concat((pd.read_csv(f) for f in files), ignore_index=True)
report = {"rows_raw": len(df)}

# 1. standardize column names
df.columns = df.columns.str.strip().str.lower().str.replace(" ", "_")

# 2. types
df["date"] = pd.to_datetime(df["date"], errors="coerce")
for c in ["min_price", "max_price", "modal_price"]:
    df[c] = pd.to_numeric(df[c], errors="coerce")

# 3. standardize text
for c in ["state_name", "district_name", "market_name", "commodity_name", "variety", "grade"]:
    if c in df.columns:
        df[c] = df[c].astype(str).str.strip().str.title()

# 4. drop unusable rows
report["missing_date_or_price"] = int(df["date"].isna().sum() + df["modal_price"].isna().sum())
df = df.dropna(subset=["date", "modal_price"])
report["non_positive_price"] = int((df["modal_price"] <= 0).sum())
df = df[df["modal_price"] > 0]

# 5. duplicates
before = len(df)
df = df.drop_duplicates(subset=["date", "market_name", "commodity_name", "variety", "grade"])
report["duplicates_removed"] = before - len(df)

# 6. flag (not delete) outliers vs. the typical price for that commodity/state/month
df["ym"] = df["date"].dt.to_period("M")
med = df.groupby(["commodity_name", "state_name", "ym"])["modal_price"].transform("median")
df["is_outlier"] = (df["modal_price"] > 5 * med) | (df["modal_price"] < 0.2 * med)
report["outliers_flagged"] = int(df["is_outlier"].sum())

# 7. flag inconsistent min/max
df["bad_minmax"] = df["min_price"] > df["max_price"]
report["bad_minmax"] = int(df["bad_minmax"].sum())

df = df.drop(columns=["ym"])
report["rows_clean"] = len(df)
report["date_min"] = str(df["date"].min().date())
report["date_max"] = str(df["date"].max().date())

df.to_parquet("data/processed/prices_clean.parquet", index=False)
with open("data/processed/quality_report.json", "w") as f:
    json.dump(report, f, indent=2)

print(json.dumps(report, indent=2))
