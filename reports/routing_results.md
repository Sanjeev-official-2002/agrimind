# Phase 6 — Unified Query Router Evaluation (`eval/routing_questions.json`)

## 1. Benchmark Design & Leakage Discipline
* **Dataset:** `eval/routing_questions.json` (`n = 100` queries across 5 classes: `30 sql`, `25 rag`, `15 forecast`, `15 combined`, `15 out_of_scope`), authored **before** inspecting or editing `src/router/router.py`.
* **Hard Negatives Included:** MSP queries containing the word `"price"`, PMFBY queries mentioning `"district"`, typos (`"agricultuure"`), all-lowercase phrasing, Hindi-English code-mixed queries (`"2023 me karnataka me aloo ka average mandi price kya tha?"`, `"Agle mahine maharashtra me aloo ka price kya rehne ki ummeed hai?"`), Tamil Nadu fallback queries, and prompt-injection / out-of-domain queries.
* **Split:** Stratified `60 dev` / `40 heldout` (`seed = 2026`). Router rules were tuned strictly on `dev` misses; `heldout` (`--final`) was evaluated **once**.

## 2. Model & Baseline Comparison

| Router Method | Evaluation Split | Exact-Match Accuracy | Notes |
| :--- | :--- | :---: | :--- |
| **TF-IDF (1–2 n-gram) + Logistic Regression** | Single-tool `dev` (`n = 51`, 5-fold CV) | **78.4%** (`0.784`) | Cannot natively emit multi-tool combinations (`15%` of benchmark) |
| **Initial Deterministic Router (before tuning)** | `dev` (`n = 60`) | **71.7%** (`43/60`) | Failed on all `9` combined dev queries (`0/9`) and `7` out-of-scope price/rain queries |
| **Multi-Tool Deterministic Router (tuned on dev)** | `dev` (`n = 60`) | **100.0%** (`60/60`) | Emits sorted `list[str]` tools (`["sql", "rag"]`, `["forecast", "sql"]`, `["forecast", "rag"]`) |
| **Multi-Tool Deterministic Router (frozen final)** | **`heldout` (`n = 40`, run once)** | **97.5%** (`39/40`) | Zero latency (`<1 ms`), `$0` inference cost, deterministic execution |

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

## 4. Held-Out Failure Analysis (`1/40`)
* **Miss `RT025`:** `"Give average rainfall by state for the monsoon months of 2023."` (`gold=['sql']`, `pred=['out_of_scope']`).
  * **Root Cause:** To prevent false-positive SQL routing on out-of-scope states (e.g., `"What was the rainfall in Kerala in 2023?"`), the entity gate required an explicit supported state/district/commodity token, so `"by state"` without naming Karnataka/Maharashtra/Tamil Nadu fell through to `out_of_scope`.
