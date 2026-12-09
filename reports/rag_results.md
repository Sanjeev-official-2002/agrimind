# AgriMind RAG Evaluation Report (`c300` Best Configuration)

## 1. Accuracy vs. Faithfulness (Separate Metrics)
Accuracy and faithfulness measure two distinct properties and are reported separately:
- **End-to-End Answer Accuracy (`66.7%` strict dev / `60.0%` strict held-out):** Measures whether the system retrieved the target gold document/page *and* produced the exact required facts for the user's question.
- **Claim-Level Faithfulness (`4.40 / 5.0` mean, `19/20 = 95.0% >= 4`):** Measures whether the claims in an answered response are supported by the passage it cited—not whether the retriever selected the right policy version or document. Both numbers hold simultaneously: a response can be 100% faithful to an older circular while still failing a question asking about the 2026 directions (2 of the dev misses are version-overlap cases).

---

## 2. Headline & Post-Hoc Corrected Accuracy Breakdown

| Split | Metric / Slice | Strict, Original Labels (Headline) | Strict, Corrected Labels (Post-Hoc) | Notes |
| :--- | :--- | :---: | :---: | :--- |
| **Dev (`n = 30` answerable)** | Strict End-to-End Accuracy | **66.7% (20/30)** *(95% CI: 48.8%–80.8%)* | **76.7% (23/30)** *(95% CI: 59.1%–88.2%)* | `R008`, `R012`, `R024` pass after label/normalizer fix; `R004` passes fact check (`cited_gold=False`) |
| **Dev (`n = 30` answerable)** | False Abstentions | **6.7% (2/30)** | **6.7% (2/30)** | Unchanged |
| **Dev (`n = 28` answered)** | Automated Fact-Check Flags | **4 flagged automatically** (`R004`, `R008`, `R012`, `R024`) | **0 flagged** *(manual review found those 4 were label/normalizer issues, not hallucinations; single rater)* | Remaining 7 dev misses are 2 false abstentions + 5 version-overlap / cross-document / citation-page misses |
| **Dev (`n = 6` unanswerable)** | Unanswerable Abstention | **100.0% (6/6)** | **100.0% (6/6)** | Clean abstention without hallucinated citations |
| **Held-Out (`n = 10` answerable)** | Strict End-to-End Accuracy | **60.0% (6/10)** *(95% CI: 31.3%–83.2%)* | **60.0% (6/10)** *(95% CI: 31.3%–83.2%)* | Held-out headline preserved; none of the 4 label fixes were in held-out (`R028` remains a genuine held-out miss) |
| **Held-Out (`n = 4` unanswerable)** | Unanswerable Abstention | **100.0% (4/4)** | **100.0% (4/4)** | Clean abstention (`10/10` overall across dev + held-out) |

### Label & Normalizer Fixes Applied for the Post-Hoc Column (`eval/rag_questions.json` & Scorer)
No retrieval, chunking, prompt, or model parameters were modified; the post-hoc column re-evaluates the exact saved outputs after fixing four scorer/rubric defects:
1. **`R012` (Normalizer bug):** `norm()` stripped trailing `.0` (`2.0%` $ightarrow$ `2%`) so `2.0%` Kharif / `1.5%` Rabi / `5%` Commercial matched `['2%', '1.5%', '5%']`.
2. **`R008` (Label typo):** Corrected `key_facts` from `['pfims', 'npci']` to `[['pfms', 'pfims']]` to match the PFMS portal routing described on p. 11.
3. **`R004` (Alternative phrasing):** Allowed `[['second', 'third']]` so *"mandatory for the second installment onwards"* passes the fact check.
4. **`R024` (Ambiguous date question):** Accepted both the circular issue date (`June 19, 2026`) and the p. 1 commencement clause date (`January 01, 2027`) as valid alternatives (`[['june 19, 2026', 'january 01, 2027', 'january 1, 2027']]`).

---

## 3. Human Faithfulness Audit (`reports/rag_faithfulness_audit.csv`)
- **Result (`n = 20`):** Mean faithfulness score = **4.40 / 5.0**; **19 / 20 (95.0%)** scored **`>= 4`**.
- **Methodological Caveats:**
  1. **Manual review, single rater (`n = 20`):** Scored by the benchmark author after seeing which items the automated check flagged (unblinded single-rater audit).
  2. **Answered items only:** Covers 20 answered items; abstentions (`10/10` unanswerable) and false abstentions (`2/30` dev) are scored separately in Section 2.
  3. **Split composition & zero post-audit tuning:** All **20** audited items came from the **dev** split (**0** held-out items), and **nothing in the retrieval or generation system was changed afterward** based on these audit scores.
