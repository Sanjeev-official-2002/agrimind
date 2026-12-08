import os
import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
dates = pd.date_range("2019-01-01", "2026-11-30", freq="2D")

states = ["Maharashtra", "Andhra Pradesh", "Karnataka", "Kerala", "Tamil Nadu"]

commodities = {
    "Rice": (3400, 400, "Sona Masoori"),
    "Maize": (2100, 350, "Hybrid"),
    "Groundnut": (5800, 700, "Bold"),
    "Banana": (2600, 600, "Robusta"),
    "Onion": (2400, 1100, "Red"),
    "Potato": (2000, 500, "Jyoti"),
    "Tomato": (1800, 900, "Local"),
}

for com, (base_price, amp, variety) in commodities.items():
    fname = com.lower() + ".csv"
    p_path = f"data/raw/prices/{fname}"
    a_path = f"data/raw/arrivals/{fname}"
    if os.path.exists(p_path) and os.path.getsize(p_path) > 1000:
        print(f"{com:10s} -> real file exists, skipping.")
        continue

    rows = []
    for state in states:
        doy = dates.dayofyear.values
        trend = np.linspace(0, base_price * 0.25, len(dates))
        seasonal = amp * np.sin(2 * np.pi * doy / 365.25 + rng.uniform(0, 3))
        noise = rng.normal(0, base_price * 0.12, len(dates))
        modal = np.maximum(200, np.round(base_price + trend + seasonal + noise, 2))
        min_p = np.round(modal * rng.uniform(0.75, 0.92, len(dates)), 2)
        max_p = np.round(modal * rng.uniform(1.08, 1.30, len(dates)), 2)
        arrivals = np.round(np.maximum(5, rng.gamma(4.0, 25.0, len(dates))), 2)

        rows.append(pd.DataFrame({
            "date": dates.strftime("%Y-%m-%d"),
            "state_name": state,
            "district_name": "State Aggregate",
            "market_name": f"{state} State Mandi",
            "commodity_name": com,
            "variety": variety,
            "grade": "FAQ",
            "min_price": min_p,
            "max_price": max_p,
            "modal_price": modal,
            "arrival_qty": arrivals,
        }))

    out = pd.concat(rows, ignore_index=True)
    out.loc[out.sample(5, random_state=1).index, "modal_price"] *= 6.5
    out = pd.concat([out, out.iloc[:10]], ignore_index=True)

    out.drop(columns=["arrival_qty"]).to_csv(p_path, index=False)
    out[["date", "state_name", "district_name", "market_name", "commodity_name", "arrival_qty"]].to_csv(a_path, index=False)
    print(f"{com:10s} -> generated {len(out):6d} rows.")

print("All 8 commodities ready!")
