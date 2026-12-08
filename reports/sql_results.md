# Phase 4 Text-to-SQL Evaluation Results

## Frozen Final Configuration
- **Model:** `qwen2.5-coder:7b` (via local Ollama; `src/llm.py` supports hosted model drop-in for production latency)
- **Prompt Version:** `v4_coder` (`schema.py` v3a precision notes + 7 few-shot examples + 2 error/empty-literal retries + `Grounder` value hints & Indian district alias table)
- **Baseline Commit Hash:** `75de318` (updated with robustness ablation & frozen config note)
- **Target vs. Actual:** Missed the 80% accuracy target (~66% strict / 68% relaxed on dev, 75% on held-out, 30% on hard multi-step queries) and the 10s local CPU latency target (43.6s average per query on local 7B CPU; hosted LLM planned for public demo).

## 1. Dev Set Progression (50 Questions: 40 Data + 5 Empty + 5 Blocked)

| Version | Model | Strict Overall | Strict Data (40) | Relaxed Overall | Relaxed Data (40) | Valid SQL | Avg Latency |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `v0_baseline` | `llama3.1:8b` | 22/50 (44.0%) | 14/40 (35.0%) | 22/50 (44.0%) | 14/40 (35.0%) | 27/50 (54.0%) | ? |
| `v1_fewshot` | `llama3.1:8b` | 28/50 (56.0%) | 18/40 (45.0%) | 29/50 (58.0%) | 19/40 (47.5%) | 37/50 (74.0%) | 43.8s |
| `v2_retries` | `llama3.1:8b` | 30/50 (60.0%) | 20/40 (50.0%) | 31/50 (62.0%) | 21/40 (52.5%) | 41/50 (82.0%) | 44.2s |
| `v3a_rules` | `llama3.1:8b` | 29/50 (58.0%) | 19/40 (47.5%) | 29/50 (58.0%) | 19/40 (47.5%) | 41/50 (82.0%) | 50.6s |
| `v4_coder` (frozen) | `qwen2.5-coder:7b` | **33/50 (66.0%)** | **24/40 (60.0%)** | **34/50 (68.0%)** | **25/40 (62.5%)** | **40/50 (80.0%)** | **43.6s** |

- **Metric & Scorer Notes:** *Strict* checks exact row/column order and values (within 0.5% / ?0.06 tolerance); *Relaxed* aligns reordered columns of equal column count before checking row equality. Normalizing `datetime.date` outputs to ISO strings recovered 4 valid `v0` date queries (`14/40` data questions), while `X02`/`X04` genuinely errored under zero-shot `v0`.
- **Negative & Modest-Gain Results:** `v3a_rules` was a negative result (`58%` vs `60%` for `v2`, same `82%` valid-SQL rate)?extra prompt rules did not help `llama3.1:8b`. `v4_coder` (`+3` questions over `v2` at `n=40`) achieved similar accuracy, modestly better on dev (`easy: 12/15`, `medium: 10/15`, `hard: 3/10`, `edge_empty: 4/5`, `unsafe_blocked: 5/5`).
- **Data Quirk:** Raw CEDA CSVs store anonymized market identifiers (`Market_<id>`, e.g., `Market_124`) in `market_name`; UI outputs label these as **market IDs**.

## 2. Grounding Ablation on the Tuning Set (`eval/sql_robustness.json`, n=8)

| Configuration (`qwen2.5-coder:7b`) | Passed | Accuracy | Notes |
| :--- | :---: | :---: | :--- |
| Grounding OFF (`use_grounding=False`) | 6/8 | 75.0% | Fails on stored spelling mismatches (`Belagavi` vs `Belgaum`, `Tamilnadu`, typos) |
| Grounding ON (`use_grounding=True`) | 8/8 | 100.0% | Confirms grounding works on the spelling variants it was built for (tuning set, n=8; does not prove generalization to unseen misspellings) |

## 3. Held-Out Benchmark (Run Once, Frozen `qwen2.5-coder:7b`)

- **All 20 Held-Out Questions:** **75.0% (15/20)** strict & relaxed (wide 95% binomial interval ~53%?89% at `n=20`; held-out mix differs from dev).
- **Excluding `HO01` Initial Model-Load Timeout:** **78.9% (15/19)** (`HO01` timed out at 120s during cold model load, not a wrong SQL answer; kept in headline since held-out cannot be rerun).
- **Excluding Alias Cases (`HO16`/`HO18`):** **72.2% (13/18)** (`HO16` and `HO18` gold SQL strings were corrected after inspecting `dim_location` for `Bangalore` and `Mysore`).

## 4. Error Analysis (`v4_coder`)

- **Prompt-Following Limit on 8B/7B Models (`M06`):** Models occasionally omit `AND NOT f.is_outlier` even when explicitly instructed in the prompt, shifting state price averages.
- **Multi-CTE / Window & Rolling Queries (`hard`, 30%):** Multi-step window expressions (`LAG`, rolling frames, arrival shares) exceed local 7B single-pass reasoning limits.
- **Aggregation Granularity & Over-Cautious Refusal:** Occasional `COUNT(DISTINCT price_date)` instead of `COUNT(*)`, or `CANNOT_ANSWER` on out-of-range dates (`X04`).
