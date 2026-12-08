import json, os, re, sys

def split_sentences(t):
    return [s.strip() for s in re.split(r"(?<=[.!?;:])\s+(?=[A-Z0-9(])", t) if s.strip()]

def chunk_page(text, target, overlap):
    chunks, cur, cur_w = [], [], 0
    for s in split_sentences(text):
        w = len(s.split())
        if cur and cur_w + w > target:
            chunks.append(" ".join(cur))
            keep, kw = [], 0
            for x in reversed(cur):
                keep.insert(0, x)
                kw += len(x.split())
                if kw >= overlap:
                    break
            cur, cur_w = keep, kw
        cur.append(s)
        cur_w += w
    if cur:
        chunks.append(" ".join(cur))
    return chunks

CONFIGS = {"c150": (150, 25), "c300": (300, 45)}   # words; bge-small truncates at 512 tokens

def run(name):
    target, ov = CONFIGS[name]
    os.makedirs(f"data/index/{name}", exist_ok=True)
    n = 0
    with open(f"data/index/{name}/chunks.jsonl", "w", encoding="utf-8") as out:
        for line in open("data/processed/pages.jsonl", encoding="utf-8"):
            p = json.loads(line)
            for i, t in enumerate(chunk_page(p["text"], target, ov)):
                if len(t.split()) < 30:
                    continue            # drop fragments
                out.write(json.dumps({"chunk_id": f"{p['doc_id']}_p{p['page']}_{i}",
                                      "doc_id": p["doc_id"], "page": p["page"], "text": t}) + "\n")
                n += 1
    print(name, n, "chunks")

if __name__ == "__main__":
    for name in sys.argv[1:] or CONFIGS:
        run(name)
