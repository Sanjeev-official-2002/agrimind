import json, pickle, re, sys
import faiss, numpy as np
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer

def tok(s):
    return re.findall(r"[a-z0-9]+", s.lower())

def build(name):
    d = f"data/index/{name}"
    chunks = [json.loads(l) for l in open(f"{d}/chunks.jsonl", encoding="utf-8")]
    vecs = SentenceTransformer("BAAI/bge-small-en-v1.5").encode(
        [c["text"] for c in chunks], normalize_embeddings=True, batch_size=32, show_progress_bar=True)
    index = faiss.IndexFlatIP(vecs.shape[1])
    index.add(np.asarray(vecs, dtype="float32"))
    faiss.write_index(index, f"{d}/faiss.index")
    with open(f"{d}/bm25.pkl", "wb") as pf:
        pickle.dump(BM25Okapi([tok(c["text"]) for c in chunks]), pf)

if __name__ == "__main__":
    for name in sys.argv[1:] or ["c150", "c300"]:
        build(name)
