import json, pickle, re
import faiss, numpy as np
from sentence_transformers import CrossEncoder, SentenceTransformer

QP = "Represent this sentence for searching relevant passages: "

def tok(s):
    return re.findall(r"[a-z0-9]+", s.lower())

_emb = None

def rrf(lists, c=60):
    sc = {}
    for L in lists:
        for r, i in enumerate(L):
            sc[i] = sc.get(i, 0) + 1 / (c + r + 1)
    return [i for i, _ in sorted(sc.items(), key=lambda x: -x[1])]

class Retriever:
    def __init__(self, name="c150"):
        global _emb
        d = f"data/index/{name}"
        self.chunks = [json.loads(l) for l in open(f"{d}/chunks.jsonl", encoding="utf-8")]
        self.faiss = faiss.read_index(f"{d}/faiss.index")
        with open(f"{d}/bm25.pkl", "rb") as pf:
            self.bm25 = pickle.load(pf)
        _emb = _emb or SentenceTransformer("BAAI/bge-small-en-v1.5")
        self.emb, self._ce = _emb, None

    def dense(self, q, k=20):
        qv = self.emb.encode([QP + q], normalize_embeddings=True)
        return [int(i) for i in self.faiss.search(np.asarray(qv, dtype="float32"), k)[1][0]]

    def sparse(self, q, k=20):
        return [int(i) for i in np.argsort(-self.bm25.get_scores(tok(q)))[:k]]

    def _rerank(self, q, ids):
        if self._ce is None:
            self._ce = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")
        s = self._ce.predict([(q, self.chunks[i]["text"]) for i in ids])
        return [(ids[o], float(s[o])) for o in np.argsort(-s)]

    def search(self, q, mode="hybrid_rerank", k=5, pool=20):
        if mode == "dense":
            ranked = [(i, None) for i in self.dense(q, k)]
        elif mode == "bm25":
            ranked = [(i, None) for i in self.sparse(q, k)]
        else:
            fused = rrf([self.dense(q, pool), self.sparse(q, pool)])[:pool]
            ranked = self._rerank(q, fused) if mode == "hybrid_rerank" else [(i, None) for i in fused]
        return [(self.chunks[i], s) for i, s in ranked[:k]]
