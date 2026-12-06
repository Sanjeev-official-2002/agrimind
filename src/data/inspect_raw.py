import glob
import pandas as pd

files = glob.glob("data/raw/prices/*.csv")
print("Files found:", len(files))
df = pd.concat((pd.read_csv(f) for f in files), ignore_index=True)
print("Rows:", len(df))
print("\nColumns:", list(df.columns))
print("\nSample:\n", df.head())
print("\nMissing values:\n", df.isna().sum())
print("\nDate range:", df["date"].min(), "to", df["date"].max())
print("\nCommodities:\n", df["commodity_name"].value_counts())
print("\nStates:\n", df["state_name"].value_counts())
