# AgriMind — Unified Indian Agricultural Intelligence System

AgriMind integrates a curated DuckDB agricultural warehouse, multi-horizon horticulture price forecasting, guarded Text-to-SQL analytics, and citation-grounded government scheme RAG behind a unified query router, FastAPI backend, and single-page web UI.

## 1. System Architecture
- **Data Warehouse (`agri.duckdb`):** Star-schema DuckDB database (`fact_prices`, `fact_rainfall`, `dim_commodity`, `dim_location`) covering Onion, Potato, and Tomato wholesale mandi prices and state rainfall.
- **Phase 3 — Horticulture Price Forecasting (`src/forecasting/`):** Per-series model selection (`reports/final_model_selection.csv` across ARIMA, pooled LightGBM, and seasonal/naive baselines) with empirical 80% prediction intervals (`p10`/`p90`), coverage warnings (`59–77% vs 80% nominal`), and a `low confidence: under 2 years of history` naive fallback for Tamil Nadu.
- **Phase 4 — Guarded Text-to-SQL (`src/sql_agent/`):** Read-only DuckDB query generation with schema/location grounding, regex + AST-level DDL/DML blocking, and empty-result retry logic.
- **Phase 5 — Policy & Scheme RAG (`src/rag/`):** Hybrid retrieval (`c300` chunks: `BAAI/bge-small-en-v1.5` dense + BM25 + `cross-encoder/ms-marco-MiniLM-L-6-v2` reranker, `k=4`, `thresh=0.0`) over 15 SHA-256 verified Indian agricultural scheme PDFs (PM-KISAN, PMFBY, AIF, KCC, Soil Health Card, MSP) with strict `[doc_id, p.X]` citations and abstention on unanswerable queries.
- **Phase 6 — Unified Router, FastAPI & Web UI (`src/router/`, `src/api/`, `app/`):** Deterministic domain router dispatching queries across `sql`, `forecast`, `rag`, and `out_of_scope` abstention.

## 2. Frozen Benchmark Summary
- **Forecasting (Held-Out Jan–Oct 2025, `n=10`):** ARIMA achieved `4.6%` MAPE on Potato Maharashtra (`41%` lower than naive `7.8%`) and `6.4%` on Potato Karnataka; empirical 80% intervals calibrated via out-of-sample residual quantiles (`reports/phase3_forecasting_summary.md`).
- **Text-to-SQL (Held-Out `n=20`, `qwen2.5-coder:7b`):** `75.0%` strict & relaxed execution accuracy (`78.9%` excluding initial cold model-load timeout), `100%` (`8/8`) location-grounding robustness, and `100%` (`5/5`) unsafe-SQL blocking (`reports/sql_results.md`).
- **Policy RAG (`c300`, `thresh=0.0`, `llama3.1:8b`):** `90.0%` Hit@5 and `0.736` MRR@10 on retrieval ablation; `66.7%` strict (`80.0%` incl. valid cross-document citations) on dev (`n=36`) and `60.0%` strict on held-out (`n=14`), with `0%` uncited claims and `10/10` (`100%`) abstention on unanswerable queries (`reports/rag_results.md`).

## 3. Quickstart
```powershell
# 1. Run automated integration & safety tests
.\.venv\Scripts\python.exe -m pytest -v

# 2. Ensure local Ollama is running for SQL & RAG LLM generation
ollama serve

# 3. Launch FastAPI server + interactive Web UI at http://127.0.0.1:8000
.\.venv\Scripts\python.exe -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000
