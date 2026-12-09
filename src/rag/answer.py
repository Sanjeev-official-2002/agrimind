import re
from src.llm import ask_llm

IDK = "I don't know based on the available documents."
RAG_MODEL = "llama3.1:8b"

PROMPT = """You answer questions about Indian agricultural schemes using ONLY the numbered sources below.
Rules:
- Cite each claim with its source number, like [S1] or [S2][S3].
- If the sources do not contain the answer, reply exactly: I don't know based on the available documents.
- Do not use outside knowledge and do not guess numbers.

Sources:
{sources}

Question: {q}
Answer:"""

def answer_with_rag(question, retriever, k=4, thresh=None, model=RAG_MODEL):
    hits = retriever.search(question, "hybrid_rerank", k=k)
    top = hits[0][1] if hits else float("-inf")
    if not hits or (thresh is not None and top < thresh):
        return {"status": "abstained", "reason": "low retrieval score",
                "answer": IDK, "sources": [], "source_snippets": [], "top_score": top}
    src = "\n\n".join(f"[S{i}] ({c['doc_id']}, p.{c['page']})\n{c['text']}"
                      for i, (c, _) in enumerate(hits, 1))
    out = ask_llm(PROMPT.format(sources=src, q=question), model=model).strip()
    if out.lower().replace("’", "'").startswith("i don't know"):
        return {"status": "abstained", "reason": "model", "answer": IDK, "sources": [], "source_snippets": [], "top_score": top}
    nums = sorted({int(n) for n in re.findall(r"\[S(\d+)\]", out) if 1 <= int(n) <= len(hits)})
    sources = [(hits[n - 1][0]["doc_id"], hits[n - 1][0]["page"]) for n in nums]
    source_snippets = [
        {
            "doc_id": hits[n - 1][0]["doc_id"],
            "page": hits[n - 1][0]["page"],
            "snippet": " ".join(str(hits[n - 1][0].get("text", "")).split())[:240],
        }
        for n in nums
    ]
    text = re.sub(r"\[S(\d+)\]",
                  lambda m: (f"[{hits[int(m.group(1))-1][0]['doc_id']}, p.{hits[int(m.group(1))-1][0]['page']}]"
                             if 1 <= int(m.group(1)) <= len(hits) else ""), out)
    return {"status": "answered" if sources else "uncited", "answer": text,
            "sources": sources, "source_snippets": source_snippets, "top_score": top}
