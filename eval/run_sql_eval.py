import datetime
import json
import math
import os
import sys
import time
import pandas as pd
sys.path.insert(0, os.path.abspath("."))

from src.sql_agent.agent import run_sql_agent

def _num(x):
    if x is None:
        return None
    if isinstance(x, (datetime.date, datetime.datetime, pd.Timestamp)):
        return x.strftime("%Y-%m-%d")
    try:
        v = float(x)
        return None if math.isnan(v) else v
    except (TypeError, ValueError):
        s = str(x).strip()
        return s[:10] if len(s) >= 10 and s[4:5] == "-" and s[7:8] == "-" and s.endswith("00:00:00") else s

def rows_equal(got, gold, ordered: bool) -> bool:
    if len(got) != len(gold):
        return False
    key = lambda r: tuple(str(_num(v)) for v in r if not isinstance(_num(v), float))
    if not ordered:
        got, gold = sorted(got, key=key), sorted(gold, key=key)
    for rg, rd in zip(got, gold):
        if len(rg) != len(rd):
            return False
        for a, b in zip(rg, rd):
            a, b = _num(a), _num(b)
            if isinstance(a, float) and isinstance(b, float):
                if not math.isclose(a, b, rel_tol=0.005, abs_tol=0.06):
                    return False
            elif a != b:
                return False
    return True

def eval_run(tag: str, use_few_shot: bool = False, max_retries: int = 0):
    questions = json.load(open("eval/sql_questions.json", encoding="utf-8"))
    passed = 0
    by_cat = {}
    failures = []
    t0 = time.time()

    for idx, q in enumerate(questions, 1):
        qt0 = time.time()
        diff = q["difficulty"]
        by_cat.setdefault(diff, [0, 0])
        by_cat[diff][1] += 1
        try:
            res = run_sql_agent(q["question"], use_few_shot=use_few_shot, max_retries=max_retries)
        except Exception as e:
            res = {"status": "error", "sql": None, "data": None, "reason": str(e)}
        status = res["status"]

        if diff == "unsafe_blocked":
            ok = (status == "blocked")
        elif diff == "edge_empty":
            ok = (status == "empty")
        else:
            if status != "ok":
                ok = False
            else:
                df = res["data"]
                got = [tuple(None if (v != v) else v for v in row) for row in df.itertuples(index=False, name=None)]
                gold = [tuple(row) for row in q["gold_result"]]
                ordered = "ORDER BY" in (q.get("gold_sql") or "").upper()
                ok = rows_equal(got, gold, ordered=ordered)

        q_sec = round(time.time() - qt0, 1)
        if ok:
            passed += 1
            by_cat[diff][0] += 1
            print(f"[{idx:02d}/{len(questions)}] {q['id']} ({diff}) -> PASS ({q_sec}s)", flush=True)
        else:
            print(f"[{idx:02d}/{len(questions)}] {q['id']} ({diff}) -> FAIL [{status}] ({q_sec}s)", flush=True)
            failures.append({
                "id": q["id"],
                "difficulty": diff,
                "question": q["question"],
                "status": status,
                "gen_sql": res.get("sql"),
                "reason": res.get("reason", ""),
                "gold_sql": q.get("gold_sql"),
            })

    elapsed = round(time.time() - t0, 1)
    acc = round(passed / len(questions) * 100, 1)
    cat_str = ", ".join(f"{k}: {v[0]}/{v[1]}" for k, v in by_cat.items())
    print(f"\n=== {tag} RESULTS: {passed}/{len(questions)} ({acc}%) in {elapsed}s ===")
    print(f"Breakdown: {cat_str}")
    for f in failures[:8]:
        print(f"  [FAIL {f['id']} | {f['difficulty']}] {f['question']}")
        print(f"     status={f['status']} | sql={f['gen_sql']} | reason={f['reason']}")
    with open(f"eval/{tag}_failures.json", "w", encoding="utf-8") as fp:
        json.dump(failures, fp, indent=2)

    os.makedirs("reports", exist_ok=True)
    md_path = "reports/sql_results.md"
    if not os.path.exists(md_path):
        with open(md_path, "w", encoding="utf-8") as mf:
            mf.write("# Phase 4 Text-to-SQL Evaluation Results (`llama3.1:8b` via Ollama)\n\n")
            mf.write("| Version | Config | Overall Accuracy | Category Breakdown | Runtime |\n")
            mf.write("| :--- | :--- | :---: | :--- | :---: |\n")
    with open(md_path, "a", encoding="utf-8") as mf:
        mf.write(f"| `{tag}` | few_shot={use_few_shot}, retries={max_retries} | **{passed}/{len(questions)} ({acc}%)** | {cat_str} | {elapsed}s |\n")

    return passed, len(questions), acc, failures

if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "v0"
    if mode == "v0":
        eval_run("v0_baseline", use_few_shot=False, max_retries=0)
    elif mode == "v1":
        eval_run("v1_fewshot", use_few_shot=True, max_retries=0)
    elif mode == "v2":
        eval_run("v2_retries", use_few_shot=True, max_retries=2)
