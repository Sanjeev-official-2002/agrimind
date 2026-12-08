import json, re, sys, time
from src.rag.retrieve import Retriever
from src.rag.answer import answer_with_rag

def norm(s):
    s = re.sub(r"(?<=\d),(?=\d)", "", s.lower())
    return re.sub(r"\s+", " ", s).strip()

if __name__ == "__main__":
    split = "heldout" if "--final" in sys.argv else "dev"
    thresh = float(sys.argv[sys.argv.index("--thresh") + 1]) if "--thresh" in sys.argv else None
    cfg = sys.argv[sys.argv.index("--config") + 1] if "--config" in sys.argv else "c150"
    R = Retriever(cfg)
    qs = [q for q in json.load(open("eval/rag_questions.json", encoding="utf-8")) if q["split"] == split]
    rows = []
    for q in qs:
        t = time.time()
        out = answer_with_rag(q["question"], R, thresh=thresh)
        row = {"id": q["id"], "answerable": q["answerable"], "status": out["status"],
               "top_score": out["top_score"], "latency": time.time() - t, "answer": out["answer"]}
        if q["answerable"]:
            want = {(g["doc"], p) for g in q["gold"] for p in g["pages"]}
            row["facts_ok"] = all(norm(f) in norm(out["answer"]) for f in q["key_facts"])
            row["cited_gold"] = any(s in want for s in out["sources"])
        rows.append(row)
    ans = [r for r in rows if r["answerable"]]
    un = [r for r in rows if not r["answerable"]]
    print(f"split={split} cfg={cfg} thresh={thresh}")
    print("Answerable: correct (facts + gold citation):",
          f"{sum(r['status']=='answered' and r['facts_ok'] and r['cited_gold'] for r in ans)}/{len(ans)}",
          "| false abstention:", f"{sum(r['status']=='abstained' for r in ans)}/{len(ans)}",
          "| uncited:", f"{sum(r['status']=='uncited' for r in ans)}/{len(ans)}")
    print("Unanswerable: abstained:", f"{sum(r['status'] in ('abstained','uncited') for r in un)}/{len(un)}")
    print("Avg latency s:", round(sum(r["latency"] for r in rows) / len(rows), 1))
    with open(f"reports/rag_eval_{split}.json", "w", encoding="utf-8") as wf:
        json.dump(rows, wf, indent=2)
