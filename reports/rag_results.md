# Phase 5 — Policy RAG Evaluation & Error Analysis (`c300`, `llama3.1:8b`, `thresh=0.0`)

## 1. Headline End-to-End Metrics & 95% Wilson Confidence Intervals
- **Strict Dev Accuracy (Headline):** **20 / 30 (66.7%)** — 95% Wilson CI: **48.8% – 80.8%** (`exact facts + exact gold document & page citation`).
- **Relaxed Post-Hoc Dev Accuracy:** **24 / 30 (80.0%)** *(labeled post-hoc; counts 4 cases where facts were verified accurate against another valid corpus document such as an official FAQ rather than the primary operational guideline)*.
- **False-Abstention Rate (Answerable Dev):** **2 / 30 (6.7%)** (`R029`, `R040` abstained despite being answerable).
- **Wrong-Fact Answers (Answerable Dev):** **4 / 28 (14.3% of answered; 13.3% of all 30)** (`R004`, `R008`, `R012`, `R024`). For a policy assistant, a confident wrong answer carries higher operational risk than abstaining (`"I don't know"`), so the UI now displays the cited page and a verbatim 240-character source snippet (`source_snippets`) alongside every answer for direct user verification.
- **Unanswerable Abstention Rate:** **6 / 6 (100.0%)** on dev and **4 / 4 (100.0%)** on held-out (**10 / 10** overall). Because `thresh=0.0` leaves no retrieval-score cutoff active, abstention is driven by the LLM's refusal prompt. Most of the 10 unanswerable items are clear out-of-corpus queries; near-miss boundary queries (such as `"What is the MSP for tomato?"`, where horticultural crops lack MSP notifications) represent the primary abstention stress test and are tracked separately.
- **Held-Out Answerable Accuracy (Run Once):** **6 / 10 (60.0%)** — 95% Wilson CI: **31.3% – 83.2%** (*~60–65% with a wide confidence interval due to `n = 10`, consistent with the `66.7%` dev score*).
- **Uncited Claims:** **0%** across all answered dev and held-out responses.

## 2. Retrieval Ablation (`R0`–`R4`, Dev `n = 30`)
On a 30-question dev set, 1–2 question differences fall within sampling noise; `c300` hybrid retrieval + cross-encoder reranking (`k = 4`) achieved the best dev ranking and is used in production:

| **Version / Amendment Overlap (Wrong Facts)** | 2 | `R004`, `R012` | Original 2016 PMFBY / pre-amendment PM-KISAN text retrieved alongside revised guidelines; requires metadata version filtering |
| **Table / Header Extraction Miss (Wrong Facts)** | 2 | `R008`, `R024` | Multi-step fund-routing workflow (`R008`) and RBI circular effective date (`R024`) split across chunk boundaries |
| **Over-Abstention (`thresh=0.0` Cutoff)** | 2 | `R029`, `R040` | Uncalibrated cross-encoder logit fell below `0.0` for bank exclusion list (`R029`) and KMS 2026-27 Paddy MSP table (`R040`) |
| **Cross-Document Citation (Post-Hoc Valid Facts)** | 4 | `R003`, `R007`, `R016`, `R033` | Model cited a valid companion FAQ/guideline PDF rather than the designated primary `gold_doc` |

## 3. Dev Failure Taxonomy (`10 / 30` Non-Strict Answerable Questions)

| Failure Category | Count | Severity | Question IDs | Root Cause & Mitigation |
| :--- | :---: | :---: | :--- | :--- |
| **Version / Amendment Overlap (Wrong Facts)** | 2 | High | `R004`, `R012` | Original 2016 PMFBY / pre-amendment PM-KISAN text retrieved alongside revised guidelines; mitigated via snippet display and metadata version tags |
| **Table / Header Extraction Miss (Wrong Facts)** | 2 | High | `R008`, `R024` | Multi-step fund-routing workflow (`R008`) and RBI circular effective date (`R024`) split across chunk boundaries |
| **Over-Abstention (`thresh=0.0` Cutoff)** | 2 | Medium | `R029`, `R040` | Model abstained on bank exclusion list (`R029`) and KMS 2026-27 Paddy MSP table (`R040`) |
| **Cross-Document Citation (Post-Hoc Valid Facts)** | 4 | Low | `R003`, `R007`, `R016`, `R033` | Model cited a valid companion FAQ/guideline PDF rather than the designated primary `gold_doc` |

## 4. Human Faithfulness Audit (`reports/rag_faithfulness_audit.csv`)
- Exported 20 answered dev/held-out items (`qid`, `question`, `answer`, `cited_sources`) to `reports/rag_faithfulness_audit.csv` for manual 1–5 claim-level human scoring against the cited PDF pages (without using the local 8B model as an automated judge).
