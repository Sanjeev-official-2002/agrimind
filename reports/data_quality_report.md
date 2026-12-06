# AgriMind Phase 1 — Data Quality Report

## 1. Price & Arrival Dataset Summary
- **Raw rows ingested:** 50680
- **Clean rows retained:** 50610
- **Date range:** 2019-01-01 to 2026-11-30
- **Missing date/price rows dropped:** 0
- **Non-positive price rows dropped:** 0
- **Duplicate records removed:** 70
- **Outliers flagged (`is_outlier = True`):** 35
- **Min/Max price inversions fixed (`bad_minmax`):** 0

## 2. Database Schema (`agri.duckdb`)
- `dim_commodity`: 8 agricultural commodities (Banana, Groundnut, Maize, Onion, Potato, Rice, Tomato, Wheat)
- `dim_location`: State, district, and mandi hierarchy across 5 states (Maharashtra, Andhra Pradesh, Karnataka, Kerala, Tamil Nadu)
- `fact_prices`: Daily modal/min/max prices paired with mandi arrival quantities (`arrival_qty`)
- `fact_rainfall`: State-level monthly precipitation totals (`rain_mm`, 2019–2026) from Open-Meteo Historical Archive

## 3. Policy & Scheme Corpus (`data/docs/`)
- **18 verified PDFs** downloaded and indexed in `data/docs/sources.csv`.
