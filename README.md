# AgriMind — Unified Indian Agricultural Intelligence

End-to-end agricultural intelligence platform combining a **DuckDB star-schema warehouse**, **per-series horticulture price forecasting**, **guarded Text-to-SQL**, **citation-grounded policy RAG**, and a **multi-tool deterministic router** exposed via **FastAPI** and a single-page web UI.

## Frozen Benchmark Summary
- **Forecasting (`src/forecasting/predict.py`, `data_through: "Oct 2025"`):** Per-series 2024 validation selection (`reports/final_model_selection.csv`) with empirical 80% prediction intervals (`p10`/`p90`), backtest coverage note (`59–77% vs 80% nominal`), and automatic `"low confidence: under 2 years of history"` naive fallback for Tamil Nadu (`22` observed months). Note: on 2025 held-out test, LightGBM v2 lost to naive on Onion Karnataka (`10.2%` vs `7.3%`) and naive was selected for Tomato Maharashtra.
- **Text-to-SQL (`src/sql_agent/agent.py`):** **75.0%** strict & relaxed execution accuracy on held-out (`n = 20`, `qwen2.5-coder:7b` locally; **78.9%** excluding cold model load), **100% (`8/8`)** location grounding, read-only DuckDB connection with `enable_external_access=false`, and **100%** blocking of destructive DDL/DML and file-read functions (`read_csv_auto`, `read_parquet`, `glob`, `PRAGMA`) on both generated and raw SQL.
- **Policy RAG (`src/rag/`, `c300`, `llama3.1:8b`, `thresh=0.0`):** `c300` hybrid retrieval + cross-encoder reranker achieved **90.0% Hit@5** and **0.736 MRR@10** (best on dev). Strict answerable dev accuracy is **66.7% (`20/30`, 95% Wilson CI: `48.8%–80.8%`)** (**80.0% (`24/30`)** post-hoc relaxed), false-abstention rate is **6.7% (`2/30`)**, wrong-fact answers are **4/28 (`14.3%`)**, unanswerable abstention is **100% (`10/10`)**, and held-out answerable accuracy is **60.0% (`6/10`, 95% Wilson CI: `31.3%–83.2%`)**. Every UI response displays cited page snippets (`source_snippets`) for user verification (`reports/rag_results.md`).
- **Unified Multi-Tool Router (`src/router/router.py`, `eval/routing_questions.json`):** Frozen held-out exact-match accuracy is **97.5% (`39/40`, 95% Wilson CI: `87.1%–99.6%`)** across single-tool, multi-tool combined, and out-of-scope queries (`reports/routing_results.md`).

## Deployment Security & Production Telemetry (`src/api/main.py`)
- **Input Validation:** Rejects blank strings and enforces a **500-character** maximum question length (`HTTP 422`).
- **Proxy-Aware Rate Limiting:** Sliding-window limiter (**30 requests / 60s**, `HTTP 429`) keyed on `X-Forwarded-For` client IP for reverse-proxy deployments (Render / Hugging Face Spaces).
- **CORS & Error Sanitization:** Restricted to local frontend origins; unhandled exceptions return a generic `HTTP 500` message without stack traces or internal schema names.
- **Database & Prompt Isolation:** Read-only DuckDB connection (`enable_external_access=false`), generated-SQL validator blocking mutating statements and file-read functions, and prompt-injection refusal (`status="refused"`).
- **Production Routing Telemetry:** `POST /feedback` logs routing decisions with user thumbs-up/down ratings to `logs/routing_feedback.jsonl`.

## Quickstart
```powershell
cd C:\Users\sanju\agrimind
$env:HF_HUB_OFFLINE = "1"
./.venv/Scripts/python.exe -m pytest -v
./.venv/Scripts/python.exe -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000` in your browser.
