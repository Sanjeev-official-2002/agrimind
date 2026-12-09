# Phase 6 — Unified Query Router Evaluation (`eval/routing_questions.json`)

## 1. Benchmark Design & Leakage Discipline
- **Dataset:** `eval/routing_questions.json` (`n = 100` queries across 5 classes: `30 sql`, `25 rag`, `15 forecast`, `15 combined`, `15 out_of_scope`), authored **before** inspecting or editing `src/router/router.py`.
- **Split:** Stratified `60 dev` / `40 heldout` (`seed = 2026`). Router rules were tuned strictly on `dev` misses; `heldout` (`--final`) was evaluated **once** and never re-run after inspecting misses.
- **External User Limitation:** Because the author wrote both the benchmark and the rule patterns, held-out accuracy reflects expected phrasing; collecting 15–20 blind questions each from 3–4 independent users plus production thumbs-up/down telemetry (`POST /feedback` -> `logs/routing_feedback.jsonl`) provides ongoing realistic error discovery.

## 2. Headline Held-Out Result & Subset Baselines

| Evaluation Track | Dataset Subset | Exact-Match Accuracy | Notes |
| :--- | :--- | :---: | :--- |
| **Multi-Tool Deterministic Router (Headline)** | **Frozen Held-Out (`n = 40`, run once)** | **97.5% (`39/40`)** | **95% Wilson CI: `87.1% – 99.6%`** (`<1 ms` latency, `$0` inference cost) |
| TF-IDF (1–2 n-gram) + Logistic Regression | Single-tool `dev` (`n = 51`, 5-fold CV) | **78.4%** | Evaluated only on single-label dev subset (`n = 51`); cannot emit multi-tool pairs |
| Initial Deterministic Router (before tuning) | Full `dev` (`n = 60`, incl. `9` combined) | **71.7% (`43/60`)** | Evaluated on all `60` dev queries; missed all `9` multi-tool combinations (`0/9`) |

## 3. Frozen Held-Out Confusion Matrix (`n = 40`)

| Gold Route | Predicted Route | Count |
| :--- | :--- | :---: |
| `sql` | `sql` | 11 |
| `rag` | `rag` | 10 |
| `forecast` | `forecast` | 6 |
| `out_of_scope` | `out_of_scope` | 6 |
| `forecast + rag` | `forecast + rag` | 2 |
| `rag + sql` | `rag + sql` | 2 |
| `forecast + sql` | `forecast + sql` | 2 |
| `sql` | `out_of_scope` | 1 |

## 4. Held-Out Error Analysis & Post-Audit Fix (`RT025`)
- **Original Held-Out Miss (`1/40`):** `RT025` — `"Give average rainfall by state for the monsoon months of 2023."` (`gold=['sql']`, `pred=['out_of_scope']`).
- **Root Cause & Fix:** The entity gate required an explicit supported state/district/commodity token to reject out-of-scope states (e.g., Kerala), which inadvertently rejected aggregate `"by state"` queries. Added `"by state"` / `"across states"` / `"all states"` to `SUPPORTED_ENTITY_RE` in `src/router/router.py` after freezing the held-out report (`39/40` remains the reported held-out score).

## External Blind Benchmark (Pending Classmate Collection)
- **Status:** Harness implemented (`eval/run_routing_eval.py --external` reading `eval/routing_external.json`), **not yet executed on external data** (no external accuracy is reported yet).
- **Collection Protocol:** Collecting ~15 blind questions each from 3 classmates (`>= 40` total, written in their own words across any language mix without viewing the router or dev/held-out sets) to run once and report alongside the **97.5% (`39/40`)** frozen held-out accuracy.
