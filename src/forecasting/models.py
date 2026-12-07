import warnings
import logging
import numpy as np
import pandas as pd
import lightgbm as lgb
from statsmodels.tsa.arima.model import ARIMA

logging.getLogger("cmdstanpy").setLevel(logging.WARNING)
logging.getLogger("prophet").setLevel(logging.WARNING)

# ---------- ARIMA: pick the best of a few small orders by AIC, refit each step ----------
def arima_fn(train, h, orders=((1, 1, 0), (0, 1, 1), (1, 1, 1))):
    best, best_aic = None, np.inf
    for o in orders:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                m = ARIMA(train, order=o).fit()
            if m.aic < best_aic:
                best, best_aic = m, m.aic
        except Exception:
            pass
    return float(best.forecast(h).iloc[-1]) if best else float(train.iloc[-1])

# ---------- Prophet ----------
def prophet_fn(train, h):
    from prophet import Prophet
    d = pd.DataFrame({"ds": train.index, "y": train.values})
    m = Prophet(
        yearly_seasonality=len(train) >= 24,
        weekly_seasonality=False,
        daily_seasonality=False,
    )
    m.fit(d)
    fut = m.make_future_dataframe(periods=h, freq="MS")
    return float(m.predict(fut)["yhat"].iloc[-1])

# ---------- LightGBM: one pooled model, predicts next-month price RATIO ----------
FEATS = ["r2", "r3", "r12", "mean3", "std3", "month_num", "commodity", "state"]

def make_features(series_dict):
    frames = []
    for (com, st), y in series_dict.items():
        d = pd.DataFrame({"price": y})
        d["lag1"] = d.price.shift(1)
        d["r2"] = d.price.shift(2) / d.lag1
        d["r3"] = d.price.shift(3) / d.lag1
        d["r12"] = d.price.shift(12) / d.lag1
        d["mean3"] = d.price.shift(1).rolling(3).mean() / d.lag1
        d["std3"] = d.price.shift(1).rolling(3).std() / d.lag1
        d["month_num"] = d.index.month
        d["commodity"], d["state"] = com, st
        d["target"] = d.price / d.lag1
        frames.append(d.reset_index())
    F = pd.concat(frames, ignore_index=True)
    for c in ("commodity", "state"):
        F[c] = F[c].astype("category")
    return F

def lgbm_rolling(series_dict, test_start="2024-01-01", params=None):
    params = params or dict(
        n_estimators=200,
        learning_rate=0.03,
        num_leaves=8,
        min_child_samples=10,
        subsample=0.8,
        subsample_freq=1,
        colsample_bytree=0.8,
        verbose=-1,
        random_state=42,
    )
    F = make_features(series_dict)
    months = sorted(F[F.month >= test_start].month.unique())
    out = {k: [] for k in series_dict}
    for t in months:
        train = F[(F.month < t)].dropna(subset=["target", "lag1"])
        test = F[F.month == t].dropna(subset=["lag1"])
        model = lgb.LGBMRegressor(**params).fit(train[FEATS], train["target"])
        pred = test["lag1"].values * model.predict(test[FEATS])
        for (_, row), p in zip(test.iterrows(), pred):
            out[(row.commodity, row.state)].append(
                {"date": t, "actual": row.price, "pred": p}
            )
    return {k: pd.DataFrame(v) for k, v in out.items()}
