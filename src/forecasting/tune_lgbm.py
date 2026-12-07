import os, sys
sys.path.insert(0, os.path.abspath("src/forecasting"))

import duckdb, mlflow, numpy as np, pandas as pd, lightgbm as lgb
from prepare import get_series
from evaluate import rolling_eval, mape, naive

COMS, STS = ["Tomato", "Onion", "Potato"], ["Karnataka", "Maharashtra"]
series = {(c, s): get_series(c, s) for c in COMS for s in STS}

# Load Open-Meteo state-level monthly rainfall proxy from agri.duckdb
con = duckdb.connect("agri.duckdb", read_only=True)
rain_df = con.sql("""
    SELECT state,
           MAKE_DATE(CAST(year AS INT), CAST(month AS INT), 1) AS month,
           rain_mm
    FROM fact_rainfall
""").df()
rain_df["month"] = pd.to_datetime(rain_df["month"])

def build_variant_features(series_dict, include_r12=True, extra_lags=False, include_rain=False):
    frames = []
    for (com, st), y in series_dict.items():
        d = pd.DataFrame({"price": y})
        d["lag1"] = d.price.shift(1)
        d["r2"] = d.price.shift(2) / d.lag1
        d["r3"] = d.price.shift(3) / d.lag1
        if include_r12:
            d["r12"] = d.price.shift(12) / d.lag1
        if extra_lags:
            d["r4"] = d.price.shift(4) / d.lag1
            d["r6"] = d.price.shift(6) / d.lag1
            d["mom1"] = d.lag1 / d.price.shift(2)
        d["mean3"] = d.price.shift(1).rolling(3).mean() / d.lag1
        d["std3"] = d.price.shift(1).rolling(3).std() / d.lag1
        d["month_num"] = d.index.month
        d["commodity"], d["state"] = com, st
        d["target"] = d.price / d.lag1
        d = d.reset_index()
        if include_rain:
            d = d.merge(rain_df[rain_df["state"] == st][["month", "rain_mm"]], on="month", how="left")
            d["rain_lag1"] = d["rain_mm"].shift(1)
            d["rain_lag2"] = d["rain_mm"].shift(2)
            d = d.drop(columns=["rain_mm"])
        frames.append(d)
    F = pd.concat(frames, ignore_index=True)
    for c in ("commodity", "state"):
        F[c] = F[c].astype("category")
    return F

def run_lgbm_variant(F, feat_cols, params, test_start="2024-01-01"):
    months = sorted(F[F.month >= test_start].month.unique())
    out = {k: [] for k in series}
    for t in months:
        train = F[F.month < t].dropna(subset=["target", "lag1"])
        test = F[F.month == t].dropna(subset=["lag1"])
        model = lgb.LGBMRegressor(**params).fit(train[feat_cols], train["target"])
        pred = test["lag1"].values * model.predict(test[feat_cols])
        for (_, row), p in zip(test.iterrows(), pred):
            out[(row.commodity, row.state)].append({"date": t, "actual": row.price, "pred": p})
    return {k: pd.DataFrame(v) for k, v in out.items()}

def split_mape(r):
    r = r.dropna()
    val, test = r[r.date < "2025-01-01"], r[r.date >= "2025-01-01"]
    return mape(val.actual, val.pred), mape(test.actual, test.pred)

variants = [
    (
        "lgbm_v1_no_r12_leaves4",
        build_variant_features(series, include_r12=False, extra_lags=False, include_rain=False),
        ["r2", "r3", "mean3", "std3", "month_num", "commodity", "state"],
        dict(n_estimators=150, learning_rate=0.03, num_leaves=4, min_child_samples=12,
             subsample=0.8, subsample_freq=1, colsample_bytree=0.8, verbose=-1, random_state=42),
    ),
    (
        "lgbm_v2_extra_lags",
        build_variant_features(series, include_r12=False, extra_lags=True, include_rain=False),
        ["r2", "r3", "r4", "r6", "mom1", "mean3", "std3", "month_num", "commodity", "state"],
        dict(n_estimators=150, learning_rate=0.03, num_leaves=6, min_child_samples=10,
             subsample=0.8, subsample_freq=1, colsample_bytree=0.8, verbose=-1, random_state=42),
    ),
    (
        "lgbm_v3_with_rainfall",
        build_variant_features(series, include_r12=False, extra_lags=True, include_rain=True),
        ["r2", "r3", "r4", "r6", "mom1", "mean3", "std3", "rain_lag1", "rain_lag2", "month_num", "commodity", "state"],
        dict(n_estimators=150, learning_rate=0.03, num_leaves=6, min_child_samples=10,
             subsample=0.8, subsample_freq=1, colsample_bytree=0.8, verbose=-1, random_state=42),
    ),
]

mlflow.set_experiment("agri_price_forecast")
base_df = pd.read_csv("reports/forecast_results.csv")
new_rows = []

for vname, F_var, fcols, params in variants:
    preds = run_lgbm_variant(F_var, fcols, params)
    for (c, s), y in series.items():
        base_val = base_df[(base_df.commodity == c) & (base_df.state == s) & (base_df.model == "naive")]["val_mape"].iloc[0]
        v, t = split_mape(preds[(c, s)])
        with mlflow.start_run(run_name=f"{vname}_{c}_{s}"):
            mlflow.log_params({"model": vname, "commodity": c, "state": s, "num_leaves": params["num_leaves"]})
            mlflow.log_metrics({
                "val_mape": v,
                "test_mape": t,
                "val_gain_vs_naive_pct": (base_val - v) / base_val * 100,
            })
        new_rows.append({
            "commodity": c, "state": s, "model": vname,
            "val_mape": round(v, 1), "test_mape": round(t, 1),
            "val_gain_%": round((base_val - v) / base_val * 100, 1),
        })

all_res = pd.concat([base_df, pd.DataFrame(new_rows)], ignore_index=True)
all_res.to_csv("reports/forecast_results.csv", index=False)

print("=== FULL VALIDATION MAPE COMPARISON (2024, n=12) ===")
print(all_res.pivot_table(index=["commodity", "state"], columns="model", values="val_mape").round(1))
