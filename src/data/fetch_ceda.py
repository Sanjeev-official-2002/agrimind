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

os.makedirs("data/raw/prices", exist_ok=True)
os.makedirs("data/raw/arrivals", exist_ok=True)

geo_resp = requests.get(f"{BASE}/agmarknet/geographies", headers=HDR, timeout=60)
if geo_resp.status_code == 429:
    secs = int(geo_resp.headers.get("Retry-After", 0))
    print(f"CEDA quota still cooling down. Retry-After: {secs}s (~{round(secs/60, 1)} mins).")
    raise SystemExit(1)
geo_resp.raise_for_status()

geos = geo_resp.json()["output"]["data"]
state_districts = {}
district_names = {}
for g in geos:
    sid = g.get("census_state_id")
    did = g.get("census_district_id")
    if sid in STATES.values() and did is not None:
        state_districts.setdefault(sid, set()).add(int(did))
        district_names[int(did)] = g.get("census_district_name") or f"District_{did}"

def post_with_backoff(endpoint, payload):
    for attempt in range(3):
        try:
            r = requests.post(f"{BASE}/agmarknet/{endpoint}", headers=HDR, json=payload, timeout=90)
            if r.status_code == 200:
                return r.json().get("output", {}).get("data", [])
            elif r.status_code == 429:
                secs = int(r.headers.get("Retry-After", 0))
                print(f"  Rate limited (429). Retry-After={secs}s (~{round(secs/60, 1)} mins). Stopping safely to resume later.")
                raise SystemExit(1)
            else:
                print(f"  HTTP {r.status_code} on {endpoint}: {r.text[:150]}")
                time.sleep(3)
        except SystemExit:
            raise
        except Exception as e:
            print(f"  Retry {attempt+1} error: {e}")
            time.sleep(3)
    return []

for com_name, com_id in COMMODITIES.items():
    fname = com_name.lower() + ".csv"
    p_path = f"data/raw/prices/{fname}"
    a_path = f"data/raw/arrivals/{fname}"

    if os.path.exists(p_path) and os.path.getsize(p_path) > 1000 and os.path.exists(a_path) and os.path.getsize(a_path) > 1000:
        print(f"{com_name:10s} -> already downloaded, skipping.")
        continue

    price_rows, arrival_rows = [], []
    for state_name, state_id in STATES.items():
        dists = sorted(state_districts.get(state_id, []))
        payload = {
            "commodity_id": com_id,
            "state_id": state_id,
            "district_id": dists,
            "from_date": "2019-01-01",
            "to_date": "2026-12-06",
        }
        p_data = post_with_backoff("prices", payload)
        time.sleep(1.0)
        q_data = post_with_backoff("quantities", payload)
        time.sleep(1.0)

        for row in p_data:
            did = row.get("census_district_id")
            mid = row.get("market_id")
            price_rows.append({
                "date": str(row.get("date", ""))[:10],
                "state_name": state_name,
                "district_name": district_names.get(did, row.get("district_name", f"District_{did}")),
                "market_name": row.get("market_name") or (f"Market_{mid}" if mid else f"{state_name} Mandi"),
                "commodity_name": com_name,
                "variety": row.get("variety", "All"),
                "grade": row.get("grade", "FAQ"),
                "min_price": row.get("min_price"),
                "max_price": row.get("max_price"),
                "modal_price": row.get("modal_price"),
            })

        for row in q_data:
            did = row.get("census_district_id")
            mid = row.get("market_id")
            arrival_rows.append({
                "date": str(row.get("date", ""))[:10],
                "state_name": state_name,
                "district_name": district_names.get(did, row.get("district_name", f"District_{did}")),
                "market_name": row.get("market_name") or (f"Market_{mid}" if mid else f"{state_name} Mandi"),
                "commodity_name": com_name,
                "arrival_qty": row.get("quantity") or row.get("arrival_qty") or row.get("arrivals"),
            })

    if price_rows:
        pd.DataFrame(price_rows).to_csv(p_path, index=False)
    if arrival_rows:
        pd.DataFrame(arrival_rows).to_csv(a_path, index=False)
    print(f"{com_name:10s} -> market-level prices: {len(price_rows):7d} rows | arrivals: {len(arrival_rows):7d} rows")
