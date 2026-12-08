# Phase 5: Policy & Scheme RAG Evaluation Report

## 1. Corpus & Experimental Setup
- **Corpus:** 15 verified English Indian agricultural scheme PDFs (PM-KISAN, PMFBY, AIF, KCC, Soil Health Card, MSP for MS 2025-26 & MS 2026-27), SHA-256 frozen in \data/docs/sources.csv\.
- **Dataset:** 50 human-verified QA items (\eval/rag_questions.json\), split deterministically (\seed=2026\) into **36 dev** (30 answerable, 6 unanswerable) and **14 held-out** (10 answerable, 4 unanswerable).
- **Selected Pipeline:** \c300\ hybrid retrieval (FAISS \BAAI/bge-small-en-v1.5\ + BM25 + \cross-encoder/ms-marco-MiniLM-L-6-v2\ reranker, \k=4\), calibrated abstention threshold \	hresh=0.0\, and local \llama3.1:8b\ (um_ctx=4096\, um_predict=160\).
- **Retrieval Benchmark (Dev):** \c300\ hybrid rerank achieved **90.0% Hit@5** and **0.736 MRR@10** (outperforming \c150\ at 77.0% Hit@5).

## 2. End-to-End Generation & Abstention Results

| Split | Total Qs | Answerable Exact (Facts + Gold Cite) | False Abstention | Uncited Answers | Unanswerable Abstained | Avg Latency (s) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Dev (\seed=2026\)** | 36 | 20/30 (66.7%) | 2/30 (6.7%) | 0/30 (0.0%) | 6/6 (100.0%) | 138.3 |
| **Held-Out (Final)** | 14 | 6/10 (60.0%) | 1/10 (10.0%) | 0/10 (0.0%) | 4/4 (100.0%) | 137.5 |

## 3. Held-Out Error & Safety Breakdown
- **Zero Hallucination on Unanswerable Queries:** 4/4 held-out unanswerable items scored between \-1.30\ and \-8.02\ on the cross-encoder reranker and abstained immediately in ~3.7–4.4s without invoking the LLM.
- **Zero Uncited Outputs:** 0/10 held-out and 0/30 dev answers lacked \[doc_id, p.X]\ citations.
- **Residual Misses:** 3 held-out items (\R002\, \R023\, \R028\) reflected strict lexical key-fact or cross-document citation mismatches rather than fabricated numbers, and 1 item (\R039\) was a conservative false abstention.
