import os
import time
import requests
import pandas as pd

with open(".env", encoding="utf-8-sig") as f:
    for line in f:
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.strip().split("=", 1)
            os.environ[k] = v

HDR = {
    "Authorization": f"Bearer {os.environ['CEDA_API_KEY']}",
    "Content-Type": "application/json",
}
BASE = "https://api.ceda.ashoka.edu.in/v1"

COMMODITIES = {
    "Wheat": 1,
    "Rice": 3,
    "Maize": 4,
    "Groundnut": 10,
    "Banana": 19,
    "Onion": 23,
    "Potato": 24,
    "Tomato": 78,
}

STATES = {
    "Maharashtra": 27,
    "Andhra Pradesh": 28,
    "Karnataka": 29,
    "Kerala": 32,
    "Tamil Nadu": 33,
}

DATE_RANGES = [
    ("2019-01-01", "2022-12-31"),
    ("2023-01-01", "2026-12-06"),
]

def fetch_endpoint(endpoint, com_id, state_id):
    all_rows = []
    for start, end in DATE_RANGES:
        payload = {
            "commodity_id": com_id,
            "state_id": state_id,
            "from_date": start,
            "to_date": end,
        }
        for attempt in range(5):
            try:
                r = requests.post(f"{BASE}/agmarknet/{endpoint}", headers=HDR, json=payload, timeout=60)
                if r.status_code == 200:
                    data = r.json().get("output", {}).get("data", [])
                    all_rows.extend(data)
                    break
                elif r.status_code == 429:
                    wait = 10 * (attempt + 1)
                    print(f"  Rate limited (429), sleeping {wait}s...")
                    time.sleep(wait)
                else:
                    print(f"  HTTP {r.status_code} ({endpoint} com={com_id} state={state_id}): {r.text[:120]}")
                    time.sleep(3)
            except Exception as e:
                print(f"  Error ({endpoint} com={com_id} state={state_id}): {e}")
                time.sleep(3)
        time.sleep(1.2)
    return all_rows

for com_name, com_id in COMMODITIES.items():
    fname = com_name.lower() + ".csv"
    p_path = f"data/raw/prices/{fname}"
    a_path = f"data/raw/arrivals/{fname}"
    if os.path.exists(p_path) and os.path.getsize(p_path) > 100 and os.path.exists(a_path) and os.path.getsize(a_path) > 100:
        print(f"{com_name:10s} -> already downloaded, skipping.")
        continue

    price_rows = []
    arrival_rows = []
    for state_name, state_id in STATES.items():
        p_data = fetch_endpoint("prices", com_id, state_id)
        for row in p_data:
            price_rows.append({
                "date": str(row.get("date", ""))[:10],
                "state_name": state_name,
                "district_name": row.get("district_name", "State Aggregate"),
                "market_name": row.get("market_name", f"{state_name} State Mandi"),
                "commodity_name": com_name,
                "variety": row.get("variety", "All"),
                "grade": row.get("grade", "FAQ"),
                "min_price": row.get("min_price"),
                "max_price": row.get("max_price"),
                "modal_price": row.get("modal_price"),
            })

        q_data = fetch_endpoint("quantities", com_id, state_id)
        for row in q_data:
            arrival_rows.append({
                "date": str(row.get("date", ""))[:10],
                "state_name": state_name,
                "district_name": row.get("district_name", "State Aggregate"),
                "market_name": row.get("market_name", f"{state_name} State Mandi"),
                "commodity_name": com_name,
                "arrival_qty": row.get("quantity") or row.get("arrival_qty") or row.get("arrivals"),
            })

    if price_rows:
        pd.DataFrame(price_rows).to_csv(p_path, index=False)
    if arrival_rows:
        pd.DataFrame(arrival_rows).to_csv(a_path, index=False)
    print(f"{com_name:10s} -> prices: {len(price_rows):6d} rows | arrivals: {len(arrival_rows):6d} rows")

print("Done!")
