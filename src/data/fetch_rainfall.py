import os
import requests
import pandas as pd

os.makedirs("data/raw/rainfall", exist_ok=True)

# State capital/central coordinates for monthly state rainfall aggregation
STATE_COORDS = {
    "Maharashtra": (19.7515, 75.7139),
    "Andhra Pradesh": (15.9129, 79.7400),
    "Karnataka": (15.3173, 75.7139),
    "Kerala": (10.8505, 76.2711),
    "Tamil Nadu": (11.1271, 78.6569),
}

rows = []
for state, (lat, lon) in STATE_COORDS.items():
    url = (
        f"https://archive-api.open-meteo.com/v1/archive?"
        f"latitude={lat}&longitude={lon}&start_date=2019-01-01&end_date=2026-11-30"
        f"&daily=precipitation_sum&timezone=Asia%2FKolkata"
    )
    r = requests.get(url, timeout=60)
    r.raise_for_status()
    daily = r.json()["daily"]
    df_d = pd.DataFrame({"date": pd.to_datetime(daily["time"]), "rain_mm": daily["precipitation_sum"]})
    df_d["year"] = df_d["date"].dt.year
    df_d["month"] = df_d["date"].dt.month
    monthly = df_d.groupby(["year", "month"], as_index=False)["rain_mm"].sum()
    monthly["state"] = state
    monthly["rain_mm"] = monthly["rain_mm"].round(2)
    rows.append(monthly[["state", "year", "month", "rain_mm"]])
    print(f"{state:15s} -> {len(monthly)} monthly records fetched")

rain_df = pd.concat(rows, ignore_index=True)
rain_df.to_csv("data/raw/rainfall/monthly_rainfall.csv", index=False)
print(f"\nSaved {len(rain_df)} rows to data/raw/rainfall/monthly_rainfall.csv")
