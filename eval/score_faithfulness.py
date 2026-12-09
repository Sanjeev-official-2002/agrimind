import csv
import json
from pathlib import Path

AUDIT_CSV = Path("reports/rag_faithfulness_audit.csv")
CHUNKS_PATH = next(Path(".").rglob("*chunks*.jsonl"), Path("data/chunks.jsonl"))
KNOWN_WRONG = {"R004", "R008", "R012", "R024"}


def load_page_lookup() -> dict[tuple[str, int], str]:
    lookup: dict[tuple[str, int], list[str]] = {}
    if not CHUNKS_PATH.exists():
        return {}
    with open(CHUNKS_PATH, encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            key = (str(row.get("doc_id", "")), int(row.get("page", 0)))
            lookup.setdefault(key, []).append(" ".join(str(row.get("text", "")).split()))
    return {k: " ... ".join(v) for k, v in lookup.items()}


def summarize(rows: list[dict]) -> None:
    scored = [int(r["faithfulness_score_1_to_5"]) for r in rows if str(r.get("faithfulness_score_1_to_5", "")).strip().isdigit()]
    if not scored:
        print("No scores recorded yet.")
        return
    mean_score = sum(scored) / len(scored)
    ge4 = sum(1 for s in scored if s >= 4)
    print(f"\n=== FAITHFULNESS SUMMARY (n={len(scored)}/{len(rows)}) ===")
    print(f"Mean faithfulness score (1-5): {mean_score:.2f}")
    print(f"Scored >= 4: {ge4}/{len(scored)} ({ge4/len(scored):.1%})")
    for r in rows:
        if r["qid"] in KNOWN_WRONG:
            print(f"  Known wrong-fact item {r['qid']}: score={r.get('faithfulness_score_1_to_5', '')} | notes={r.get('notes', '')}")


def main() -> None:
    with open(AUDIT_CSV, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    pages = load_page_lookup()

    print("Interactive Faithfulness Scorer (1=contradicts/invents, 3=minor unsupported detail, 5=every claim supported)")
    print("Press Enter to keep existing score, or 'q' to save and exit.\n")

    for idx, r in enumerate(rows, 1):
        qid = r["qid"]
        cur = str(r.get("faithfulness_score_1_to_5", "")).strip()
        flag = " [KNOWN WRONG-FACT CASE]" if qid in KNOWN_WRONG else ""
        print(f"--- [{idx}/{len(rows)}] {qid}{flag} ---")
        print(f"QUESTION : {r['question']}")
        print(f"ANSWER   : {r['answer']}")
        print(f"CITED    : {r['cited_sources']}")
        try:
            srcs = json.loads(r["cited_sources"] or "[]")
            for item in srcs:
                doc_id, pg = item[0], int(item[1])
                txt = pages.get((doc_id, pg), "(page text not found in data/chunks.jsonl)")
                print(f"SOURCE [{doc_id}, p.{pg}]: {txt[:550]}...")
        except Exception:
            pass

        val = input(f"Enter 1-5 score [current={cur or 'blank'}]: ").strip()
        if val.lower() == "q":
            break
        if val in {"1", "2", "3", "4", "5"}:
            r["faithfulness_score_1_to_5"] = val
            note = input("Optional note (press Enter to skip): ").strip()
            if note:
                r["notes"] = note

    fieldnames = ["qid", "split", "question", "answer", "cited_sources", "faithfulness_score_1_to_5", "failure_cause_if_any", "notes"]
    with open(AUDIT_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)

    summarize(rows)


if __name__ == "__main__":
    main()
