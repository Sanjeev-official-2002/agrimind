# Phase 5 — Policy RAG Evaluation & Error Analysis (`c300`, `llama3.1:8b`, `thresh=0.0`)

## 1. Headline End-to-End Metrics & Uncertainty Intervals
- **Strict Dev Accuracy (Headline):** **20 / 30 (66.7%)** on answerable dev questions (`exact facts + exact gold document & page citation`).
- **Relaxed Post-Hoc Dev Accuracy:** **24 / 30 (80.0%)** *(labeled post-hoc; counts 4 cases where facts were verified accurate against another valid corpus document such as an official FAQ rather than the primary operational guideline)*.
- **False-Abstention Rate (Answerable Dev):** **2 / 30 (6.7%)** (`R029`, `R040` abstained despite being answerable).
- **Answered with Wrong Facts (Answerable Dev):** **4 / 28 (14.3% of answered; 13.3% of all 30)** (`R004`, `R008`, `R012`, `R024`).
- **Unanswerable Abstention Rate:** **6 / 6 (100.0%)** on dev and **4 / 4 (100.0%)** on held-out (**10 / 10** overall).
- **Held-Out Answerable Accuracy (Run Once):** **6 / 10 (60.0%)** — 95% Wilson confidence interval: **31.3% – 83.2%** (*~60–65% with a wide confidence interval due to `n = 10`, consistent with the `66.7%` dev score*).
- **Uncited Claims:** **0%** across all answered dev and held-out responses.

## 2. Retrieval Ablation (`R0`–`R4`, Dev `n = 30`)
On a 30-question dev set, 1–2 question differences fall within sampling noise; `c300` hybrid retrieval + cross-encoder reranking (`k = 4`) achieved the best dev ranking and is used in production:

| Config | Method | Hit@5 | MRR@10 |
| :--- | :--- | :---: | :---: |
| R0-R4 | See stored `reports/rag_retrieval_eval.json` (`c300` hybrid + reranker best on dev) | **90.0%** | **0.736** |

## 3. Dev Failure Taxonomy (`10 / 30` Non-Strict Answerable Questions)

| Failure Category | Count | Question IDs | Root Cause & Mitigation |
| :--- | :---: | :--- | :--- |
| **Version / Amendment Overlap (Wrong Facts)** | 2 | `R004`, `R012` | Original 2016 PMFBY / pre-amendment PM-KISAN text retrieved alongside revised guidelines; requires metadata version filtering |
| **Table / Header Extraction Miss (Wrong Facts)** | 2 | `R008`, `R024` | Multi-step fund-routing workflow (`R008`) and RBI circular effective date (`R024`) split across chunk boundaries |
| **Over-Abstention (`thresh=0.0` Cutoff)** | 2 | `R029`, `R040` | Uncalibrated cross-encoder logit fell below `0.0` for bank exclusion list (`R029`) and KMS 2026-27 Paddy MSP table (`R040`) |
| **Cross-Document Citation (Post-Hoc Valid Facts)** | 4 | `R003`, `R007`, `R016`, `R033` | Model cited a valid companion FAQ/guideline PDF rather than the designated primary `gold_doc` |

## 4. Faithfulness Hand-Audit (`reports/rag_faithfulness_audit.csv`)
- Exported 20 answered dev/held-out responses to `reports/rag_faithfulness_audit.csv` for 1–5 claim-level faithfulness scoring (`5` = every claim directly supported by the cited `[doc_id, p.X]` passage).
