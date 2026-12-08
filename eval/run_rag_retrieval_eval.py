import json, sys
import numpy as np
from src.rag.retrieve import Retriever

def first_rank(res, gold):
    want = {(g["doc"], p) for g in gold for p in g["pages"]}
    for r, (c, _) in enumerate(res, 1):
        if (c["doc_id"], c["page"]) in want:
            return r
    return None

def evaluate(name, mode, split):
    R = Retriever(name)
    qs = [q for q in json.load(open("eval/rag_questions.json", encoding="utf-8"))
          if q["answerable"] and q["split"] == split]
    rr = [first_rank(R.search(q["question"], mode, k=10), q["gold"]) for q in qs]
    hit = lambda n: np.mean([r is not None and r <= n for r in rr])
    return hit(1), hit(3), hit(5), np.mean([1 / r if r else 0 for r in rr]), len(qs)

if __name__ == "__main__":
    split = "heldout" if "--final" in sys.argv else "dev"
    print("config mode             hit@1 hit@3 hit@5  MRR@10   n")
    for name in ("c150", "c300"):
        for mode in ("dense", "bm25", "hybrid", "hybrid_rerank"):
            h1, h3, h5, mrr, n = evaluate(name, mode, split)
            print(f"{name:6s} {mode:14s} {h1:5.2f} {h3:5.2f} {h5:5.2f} {mrr:6.3f} {n:4d}")
