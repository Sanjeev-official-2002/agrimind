import numpy as np
import pandas as pd

def mape(y, yhat):
    y, yhat = np.array(y, dtype=float), np.array(yhat, dtype=float)
    return float(np.mean(np.abs((y - yhat) / y)) * 100)

def rolling_eval(y: pd.Series, forecast_fn, test_start="2024-01-01", test_end=None, h=1):
    """Rolling-origin: at each month, train on the past only, predict h ahead."""
    start = y.index.get_loc(pd.Timestamp(test_start))
    end_idx = len(y) - h + 1
    if test_end is not None:
        end_idx = min(end_idx, y.index.get_loc(pd.Timestamp(test_end)) - h + 2)
    actual, pred, dates = [], [], []
    for t in range(start, end_idx):
        train = y.iloc[:t]
        pred.append(forecast_fn(train, h))
        actual.append(y.iloc[t + h - 1])
        dates.append(y.index[t + h - 1])
    return pd.DataFrame({"date": dates, "actual": actual, "pred": pred})

naive          = lambda tr, h: tr.iloc[-1]
seasonal_naive = lambda tr, h: tr.iloc[-12 + (h - 1)]

if __name__ == "__main__":
    from prepare import get_series
    print("\n=== ROLLING-ORIGIN BASELINE MAPE (2024-01 to 2025-10, h=1) ===")
    for com in ["Tomato", "Onion", "Potato"]:
        for st in ["Karnataka", "Maharashtra"]:
            y = get_series(com, st)
            for name, fn in [("naive", naive), ("seasonal_naive", seasonal_naive)]:
                r = rolling_eval(y, fn, test_start="2024-01-01", h=1)
                print(f"{com:7s} {st:12s} {name:15s} MAPE={mape(r.actual, r.pred):5.1f}%  n={len(r)}")
