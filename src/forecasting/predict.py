import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import pandas as pd
from prepare import get_series
from evaluate import rolling_eval
from models import arima_fn

_BT = pd.read_csv("reports/forecast_final_test.csv").set_index(["commodity", "state"])

def _evidence(c: str, s: str) -> dict:
    r = _BT.loc[(c, s)]
    return {
        "backtest_2025_mape": float(r.arima_mape),
        "naive_mape_2025": float(r.naive_mape),
        "beats_naive": bool(r.arima_mape < r.naive_mape),
    }

def forecast_price(commodity: str, state: str, horizon: int = 1) -> dict:
    """Return 1-month ahead price forecast with empirical 80% intervals and 2025 backtest evidence."""
    commodity = commodity.strip().title()
    state = state.strip().title()
    y = get_series(commodity, state)
    if y.empty:
        raise ValueError(f"No data available for {commodity} in {state}.")

    last_date = y.index[-1]
    target_date = (last_date + pd.DateOffset(months=horizon)).strftime("%Y-%m")
    last_price = float(y.iloc[-1])

    # Tamil Nadu has < 24 months of history: return transparent low-confidence naive baseline
    if state == "Tamil Nadu" or len(y) < 36:
        pct_changes = y.pct_change().dropna()
        lo = last_price * (1 + float(np.quantile(pct_changes, 0.10)))
        hi = last_price * (1 + float(np.quantile(pct_changes, 0.90)))
        return {
            "commodity": commodity,
            "state": state,
            "forecast_month": target_date,
            "horizon_months": horizon,
            "model_used": "naive_fallback",
            "predicted_modal_price": round(last_price, 2),
            "pi_80_low": round(max(0.0, lo), 2),
            "pi_80_high": round(hi, 2),
            "interval_note": "backtest coverage 59-77% vs 80% nominal (empirical quantiles)",
            "confidence_note": "low confidence: under 2 years of history",
            "beats_naive": False,
        }

    # Supported states (Karnataka, Maharashtra): fit ARIMA & compute 80% empirical residual quantiles
    pred = arima_fn(y, horizon)
    hist_eval = rolling_eval(y, arima_fn, test_start="2024-01-01", h=horizon)
    residuals = (hist_eval["actual"] - hist_eval["pred"]).values
    lo = pred + float(np.quantile(residuals, 0.10))
    hi = pred + float(np.quantile(residuals, 0.90))

    ev = _evidence(commodity, state)
    note = (
        "2025 backtest beat naive baseline."
        if ev["beats_naive"]
        else "This forecast's backtest error was similar to or worse than assuming last month's price."
    )
    return {
        "commodity": commodity,
        "state": state,
        "forecast_month": target_date,
        "horizon_months": horizon,
        "model_used": "arima",
        "predicted_modal_price": round(pred, 2),
        "pi_80_low": round(max(0.0, lo), 2),
        "pi_80_high": round(hi, 2),
        "interval_note": "backtest coverage 59-77% vs 80% nominal (empirical quantiles)",
        "confidence_note": note,
        **ev,
    }

if __name__ == "__main__":
    print(forecast_price("Potato", "Maharashtra", horizon=1))
