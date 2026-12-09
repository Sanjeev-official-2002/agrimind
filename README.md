# AgriMind — Unified Indian Agricultural Intelligence

End-to-end agricultural intelligence platform combining a **DuckDB star-schema warehouse**, **per-series horticulture price forecasting**, **guarded Text-to-SQL**, **citation-grounded policy RAG**, and a **multi-tool deterministic router** exposed via **FastAPI** and a single-page web UI.

## Frozen Benchmark Summary
- **Forecasting (`src/forecasting/predict.py`, `data_through: "Oct 2025"`):** Per-series 2024 validation selection (`reports/final_model_selection.csv`) with empirical 80% prediction intervals (`p10`/`p90`), backtest coverage note (`59–77% vs 80% nominal`), and automatic `"low confidence: under 2 years of history"` naive fallback for Tamil Nadu (`22` observed months). Note: on 2025 held-out test, LightGBM v2 lost to naive on Onion Karnataka (`10.2%` vs `7.3%`) and naive was selected for Tomato Maharashtra.
- **Text-to-SQL (`src/sql_agent/agent.py`):** **75.0%** strict & relaxed execution accuracy on held-out (`n = 20`, `qwen2.5-coder:7b` locally; **78.9%** excluding cold model load), **100% (`8/8`)** location grounding, **100%** blocking of destructive DDL/DML and raw file-read functions (`read_csv_auto`, `GLOB`, `PRAGMA`).
- **Policy RAG (`src/rag/`, `c300`, `llama3.1:8b`, `thresh=0.0`):** `c300` hybrid retrieval + cross-encoder reranker achieved **90.0% Hit@5** and **0.736 MRR@10** (best on dev). Strict answerable dev accuracy is **66.7% (`20/30`)** (**80.0% (`24/30`)** post-hoc relaxed), false-abstention rate is **6.7% (`2/30`)**, unanswerable abstention is **100% (`10/10`)**, and held-out answerable accuracy is **60.0% (`6/10`, 95% Wilson CI: `31.3%–83.2%`)** (`reports/rag_results.md`).
- **Unified Multi-Tool Router (`src/router/router.py`, `eval/routing_questions.json`):** Evaluated on 100 stratified questions (`seed = 2026`, `60 dev` / `40 heldout`):
  - TF-IDF + Logistic Regression 5-fold CV (single-tool dev): **78.4%**
  - Initial deterministic router (dev, before tuning): **71.7%** (`43/60`)
  - Tuned multi-tool deterministic router (dev): **100.0%** (`60/60`)
  - Tuned multi-tool deterministic router (held-out, run once): **97.5%** (`39/40`) (`reports/routing_results.md`)

## Deployment Security & API Controls (`src/api/main.py`)
- **Input Validation:** Rejects empty/whitespace strings and enforces a **500-character** maximum question length (`HTTP 422`).
- **Rate Limiting:** Per-IP sliding-window limiter (**30 requests / 60s**, `HTTP 429`).
- **CORS & Error Sanitization:** Restricted to local frontend origins; unhandled exceptions return a generic `HTTP 500` message without stack traces or internal table names.
- **Prompt-Injection & SQL Defense:** Refuses instruction-override prompts (`status="refused"`) and blocks mutating SQL or file-read functions (`status="blocked"`).
- **Secrets Hygiene:** Verified zero API keys in repository files or git history; all external keys load via environment variables only.

## Quickstart
```powershell
cd C:\Users\sanju\agrimind
$env:HF_HUB_OFFLINE = "1"
./.venv/Scripts/python.exe -m pytest -v
./.venv/Scripts/python.exe -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000
```

Open `[http://127.0.0.1:8000](http://127.0.0.1:8000)` in your browser.
