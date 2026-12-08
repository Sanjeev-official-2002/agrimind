import collections, glob, json, os, re
from pypdf import PdfReader

def clean_pages(pages):
    n = len(pages)
    counts = collections.Counter()
    for t in pages:
        for line in {l.strip() for l in t.splitlines() if l.strip()}:
            counts[line] += 1
    repeated = {l for l, c in counts.items() if n >= 5 and c / n >= 0.3}   # headers/footers
    out = []
    for t in pages:
        lines = [l.strip() for l in t.splitlines()
                 if l.strip() and l.strip() not in repeated
                 and not re.fullmatch(r"\W*\d+\W*", l.strip())]        # bare page numbers
        txt = " ".join(lines)
        txt = re.sub(r"(\w)-\s+(\w)", r"\1\2", txt)                     # line-break hyphenation
        out.append(re.sub(r"\s+", " ", txt).strip())
    return out

if __name__ == "__main__":
    os.makedirs("data/processed", exist_ok=True)
    with open("data/processed/pages.jsonl", "w", encoding="utf-8") as f:
        for path in sorted(glob.glob("data/docs/*.pdf")):
            doc_id = os.path.splitext(os.path.basename(path))[0]
            raw = [(p.extract_text() or "") for p in PdfReader(path).pages]
            cpp = sum(len(t) for t in raw) / max(len(raw), 1)
            if cpp < 200:
                print(f"SKIP (scanned?) {doc_id}: {cpp:.0f} chars/page")
                continue
            for i, t in enumerate(clean_pages(raw), 1):
                if t:
                    f.write(json.dumps({"doc_id": doc_id, "page": i, "text": t}) + "\n")
            print(f"{doc_id}: {len(raw)} pages, {cpp:.0f} chars/page")
