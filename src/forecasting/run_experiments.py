import os
import sys
sys.path.insert(0, os.path.abspath("src/forecasting"))

import mlflow
import pandas as pd
from prepare import get_series
from evaluate import rolling_eval, mape, naive
from models import arima_fn, prophet_fn, lgbm_rolling

COMS, STS = ["Tomato", "Onion", "Potato"], ["Karnataka", "Maharashtra"]
series = {(c, s): get_series(c, s) for c in COMS for s in STS}

mlflow.set_experiment("agri_price_forecast")

def split_mape(r):
    r = r.dropna()
    val, test = r[r.date < "2025-01-01"], r[r.date >= "2025-01-01"]
    return mape(val.actual, val.pred), mape(test.actual, test.pred)

print("\nRunning LightGBM pooled rolling evaluation...")
lgb_preds = lgbm_rolling(series)

rows = []
for (c, s), y in series.items():
    print(f"Evaluating {c} - {s} (Naive, ARIMA, Prophet, LightGBM)...")
    runs = {
        "naive": rolling_eval(y, naive),
        "arima": rolling_eval(y, arima_fn),
        "prophet": rolling_eval(y, prophet_fn),
        "lightgbm": lgb_preds[(c, s)],
    }
    base_val, base_test = split_mape(runs["naive"])
    for name, r in runs.items():
        v, t = split_mape(r)
        with mlflow.start_run(run_name=f"{name}_{c}_{s}"):
            mlflow.log_params({"model": name, "commodity": c, "state": s, "horizon": 1})
            mlflow.log_metrics({
                "val_mape": v,
                "test_mape": t,
                "val_gain_vs_naive_pct": (base_val - v) / base_val * 100,
            })
        rows.append({
            "commodity": c,
            "state": s,
            "model": name,
            "val_mape": round(v, 1),
            "test_mape": round(t, 1),
            "val_gain_%": round((base_val - v) / base_val * 100, 1),
        })

res = pd.DataFrame(rows)
os.makedirs("reports", exist_ok=True)
res.to_csv("reports/forecast_results.csv", index=False)

print("\n=== VALIDATION MAPE TABLE (2024, n=12) ===")
print(res.pivot_table(index=["commodity", "state"], columns="model", values="val_mape").round(1))
