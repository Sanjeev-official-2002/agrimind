# Phase 3 Forecasting Summary (Frozen)

## 1. Clean Held-Out Test Evaluation (Jan–Oct 2025, n=10)
- **Model Selection & Generalization:** On 2024 validation (`n=12`), ARIMA beat the naive baseline on 5 of 6 series (mean gain `~11%`), but on the untouched 2025 test (`n=10`) gains largely disappeared (mean `+4.5%`, median `+0.3%`):
  - **Potato | Maharashtra:** `4.6%` ARIMA vs. `7.8%` naive (`41%` lower error — only clear win)
  - **Potato | Karnataka:** `6.4%` ARIMA vs. `6.7%` naive (`4.5%` lower — within noise at `n=10`)
  - **Onion | Maharashtra:** `17.0%` ARIMA vs. `17.1%` naive (tie)
  - **Tomato | Maharashtra:** `27.9%` naive (`naive` selected on validation)
  - **Onion | Karnataka:** `15.9%` LightGBM v2 vs. `14.6%` naive (`9%` worse — validation-set selection bias)
  - **Tomato | Karnataka:** `35.8%` ARIMA vs. `32.4%` naive (`10%` worse)
- **Other Models & Features:** Prophet (`16.3%–57.0%` val) and single-coordinate Open-Meteo state rainfall (`lgbm_v3_with_rainfall`) did not improve accuracy (possible reasons: short ~4-year series, trend extrapolation, and coarse single-coordinate rainfall).

## 2. Descriptive 22-Month Checks (2024–2025, n=22 — Includes Validation Window)
- **Post-Hoc 50/50 Naive + ARIMA Blend (descriptive):** The blend reduced the worst-case loss (`Tomato | Maharashtra`: `-16.2%` to `-4.4%` gain vs. naive) at the cost of smaller gains elsewhere (mean gain `+5.2%` vs. ARIMA's `+6.1%`). Naive still beats the blend on `Tomato | Maharashtra` (`31.5%` vs. `32.9%`).
- **Empirical 80% Prediction Interval Coverage (descriptive):** Out-of-sample residual quantiles (`10th`–`90th` percentiles) achieved `59.1%–77.3%` coverage against a nominal `80%`. Potato (`72.7%` and `77.3%`) is within sampling noise at `n=22` ($\text{SE} \approx 8.5$ pts), whereas Tomato MH (`59.1%`), Onion MH (`59.1%`), and Tomato KA (`63.6%`) are clearly too narrow—possibly due to abrupt 2024 supply shocks and a short expanding residual window.
- **Product Safeguard (`src/forecasting/predict.py`):** `forecast_price()` uses empirical residual quantiles and explicitly returns `"interval_note": "backtest coverage 59-77% vs 80% nominal (empirical quantiles)"`, 2025 backtest metrics (`_evidence`), and a `"low confidence: under 2 years of history"` naive fallback for Tamil Nadu.
