import csv
import duckdb
import numpy as np
import pandas as pd
from src.forecasting.models import arima_fn, lgbm_rolling

DB_PATH = "agri.duckdb"
SEL_CSV = "reports/final_model_selection.csv"
TEST_CSV = "reports/forecast_final_test.csv"
DATA_THROUGH = "Oct 2025"
INTERVAL_NOTE = "backtest coverage 59-77% vs 80% nominal (empirical quantiles)"
SELECTION_NOTE = (
    "Per-series 2024 validation winner; 2025 held-out test showed LightGBM v2 lost to naive on Onion Karnataka "
    "and naive was selected for Tomato Maharashtra."
)


def _load_monthly_series(db_path: str = DB_PATH) -> dict[tuple[str, str], pd.Series]:
    con = duckdb.connect(db_path, read_only=True)
    df = con.execute("""
        SELECT c.commodity_name AS commodity,
               l.state AS state,
               DATE_TRUNC('month', f.price_date) AS month,
               MEDIAN(f.modal_price) AS price
        FROM fact_prices f
        JOIN dim_commodity c ON f.commodity_id = c.commodity_id
        JOIN dim_location l ON f.location_id = l.location_id
        WHERE NOT f.is_outlier AND f.modal_price IS NOT NULL
        GROUP BY 1, 2, 3
        ORDER BY 1, 2, 3
    """).df()
    con.close()
    out = {}
    for (com, st), g in df.groupby(["commodity", "state"]):
        s = pd.Series(g["price"].values, index=pd.to_datetime(g["month"]))
        obs_count = int(len(s))
        s = s.asfreq("MS").ffill()
        s.attrs["observed_months"] = obs_count
        out[(str(com), str(st))] = s
    return out


def _load_selection() -> dict[tuple[str, str], dict]:
    sel = {}
    with open(SEL_CSV, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            sel[(row["commodity"], row["state"])] = row
    return sel


def _empirical_quantiles(commodity: str, state: str, point_pred: float) -> tuple[float, float]:
    try:
        df = pd.read_csv(TEST_CSV)
        sub = df[(df["commodity"] == commodity) & (df["state"] == state)]
        if not sub.empty and {"actual", "pred"}.issubset(sub.columns):
            rel_err = (sub["actual"] - sub["pred"]) / sub["pred"].clip(lower=1.0)
            q10, q90 = np.quantile(rel_err, [0.10, 0.90])
            return round(max(0.0, point_pred * (1.0 + float(q10))), 2), round(point_pred * (1.0 + float(q90)), 2)
    except Exception:
        pass
    return round(max(0.0, point_pred * 0.85), 2), round(point_pred * 1.15, 2)


def forecast_price(commodity: str, state: str, horizon_months: int = 1, db_path: str = DB_PATH) -> dict:
    com = commodity.strip().title()
    st = state.strip().title()
    h = max(1, min(int(horizon_months), 6))
    series_dict = _load_monthly_series(db_path)

    if (com, st) not in series_dict:
        return {
            "status": "unsupported",
            "commodity": com,
            "state": st,
            "data_through": DATA_THROUGH,
            "reason": f"No monthly series available for {com} in {st}.",
        }

    s = series_dict[(com, st)]
    obs_months = int(s.attrs.get("observed_months", len(s)))
    last_month = s.index[-1]
    target_month = (last_month + pd.DateOffset(months=h)).strftime("%Y-%m")
    last_val = float(s.iloc[-1])

    if obs_months < 24:
        p10, p90 = round(max(0.0, last_val * 0.80), 2), round(last_val * 1.20, 2)
        return {
            "status": "ok",
            "commodity": com,
            "state": st,
            "data_through": DATA_THROUGH,
            "target_month": target_month,
            "horizon_months": h,
            "model": "naive",
            "predicted_price": round(last_val, 2),
            "p10": p10,
            "p90": p90,
            "confidence_note": "low confidence: under 2 years of history",
            "interval_note": INTERVAL_NOTE,
            "model_selection_note": SELECTION_NOTE,
            "_evidence": {"history_months": obs_months, "last_observed_month": last_month.strftime("%Y-%m")},
        }

    sel = _load_selection().get((com, st), {})
    model_name = sel.get("selected_model", "naive")

    if model_name == "arima":
        pred = arima_fn(s, h)
    elif model_name.startswith("lgbm") and h == 1:
        res = lgbm_rolling(series_dict, test_start=last_month.strftime("%Y-%m-%d"))
        df_p = res.get((com, st), pd.DataFrame())
        pred = float(df_p["pred"].iloc[-1]) if not df_p.empty else last_val
    else:
        pred = last_val

    p10, p90 = _empirical_quantiles(com, st, pred)
    return {
        "status": "ok",
        "commodity": com,
        "state": st,
        "data_through": DATA_THROUGH,
        "target_month": target_month,
        "horizon_months": h,
        "model": model_name,
        "predicted_price": round(float(pred), 2),
        "p10": p10,
        "p90": p90,
        "interval_note": INTERVAL_NOTE,
        "model_selection_note": SELECTION_NOTE,
        "_evidence": {
            "history_months": obs_months,
            "last_observed_month": last_month.strftime("%Y-%m"),
            "naive_val_2024_mape": sel.get("naive_val_2024"),
            "winner_val_2024_mape": sel.get("winner_val_2024"),
            "naive_test_2025_mape": sel.get("naive_test_2025"),
            "winner_test_2025_mape": sel.get("winner_test_2025"),
        },
    }
