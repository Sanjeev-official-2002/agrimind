# Phase 4 Text-to-SQL Evaluation Results (`llama3.1:8b` via Ollama)

| Version | Config | Overall Accuracy | Category Breakdown | Runtime |
| :--- | :--- | :---: | :--- | :---: |
| `v1_fewshot` | few_shot=True, retries=0 | **28/50 (56.0%)** | easy: 13/15, medium: 4/15, hard: 1/10, edge_empty: 5/5, unsafe_blocked: 5/5 | 2188.0s |
| `v2_retries` | few_shot=True, retries=2 | **30/50 (60.0%)** | easy: 14/15, medium: 5/15, hard: 1/10, edge_empty: 5/5, unsafe_blocked: 5/5 | 2211.8s |
