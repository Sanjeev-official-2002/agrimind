# Phase 4 Text-to-SQL Evaluation Results

## 1. Dev Set Progression (50 Questions: 40 Data + 5 Empty + 5 Blocked)

| Version | Model | Strict Overall | Strict Data (40) | Relaxed Overall | Relaxed Data (40) | Valid SQL | Avg Latency |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `v0_baseline` | `llama3.1:8b` | 22/50 (44.0%) | 14/40 (35.0%) | 22/50 (44.0%) | 14/40 (35.0%) | 27/50 (54.0%) | ? |
| `v1_fewshot` | `llama3.1:8b` | 28/50 (56.0%) | 18/40 (45.0%) | 29/50 (58.0%) | 19/40 (47.5%) | 37/50 (74.0%) | 43.8s |
| `v2_retries` | `llama3.1:8b` | 30/50 (60.0%) | 20/40 (50.0%) | 31/50 (62.0%) | 21/40 (52.5%) | 41/50 (82.0%) | 44.2s |
| `v3a_rules` | `llama3.1:8b` | 29/50 (58.0%) | 19/40 (47.5%) | 29/50 (58.0%) | 19/40 (47.5%) | 41/50 (82.0%) | 50.6s |
| `v3b_robustness` (8 typos/aliases) | `llama3.1:8b` | 8/8 (100.0%) | ? | 8/8 (100.0%) | ? | 8/8 (100.0%) | ? |
| `v4_coder` (frozen) | `qwen2.5-coder:7b` | **33/50 (66.0%)** | **24/40 (60.0%)** | **34/50 (68.0%)** | **25/40 (62.5%)** | **40/50 (80.0%)** | **43.6s** |

- **Metric Disclosure:** *Strict* checks exact row/column order and values (within 0.5% / ?0.06 tolerance); *Relaxed* aligns reordered columns of equal column count before checking row equality.
- **v4 Category Breakdown:** easy: 12/15, medium: 10/15, hard: 3/10, edge_empty: 4/5, unsafe_blocked: 5/5.
- **Data Note:** Raw CEDA CSVs store anonymized market identifiers (`Market_<id>`, e.g., `Market_124`) in `market_name`; UI outputs label these as **market IDs**.

## 2. Held-Out Benchmark (Run Once, Frozen `qwen2.5-coder:7b`)

- **All 20 Held-Out Questions:** Strict **15/20 (75.0%)** | Relaxed **15/20 (75.0%)**
- **18 Held-Out Questions (excluding HO16/HO18 alias cases):** Strict **13/18 (72.2%)** | Relaxed **13/18 (72.2%)**
- *Note:* `HO16` and `HO18` gold SQL strings were corrected after inspecting `dim_location` (`Bangalore` and `Mysore` are the stored spellings).

## 3. Remaining Failure Analysis (`v4_coder`)

- **Multi-CTE / Window & Rolling Queries (`hard`):** Multi-step window expressions (`LAG`, 3-month rolling frames, top-3 arrival share) account for the bulk of remaining failures; local 7B models hit latency/reasoning limits on multi-CTE compositions.
- **Aggregation Granularity (`arrival_qty` / `COUNT`):** Occasional direct `SUM(arrival_qty)` across variety rows or `COUNT(DISTINCT price_date)` instead of `COUNT(*)`.
- **Over-cautious Refusal (`X04`):** `qwen2.5-coder:7b` returned `CANNOT_ANSWER` (`6.2s`) on one out-of-range 2026 edge case instead of executing a 0-row `SELECT` query.
