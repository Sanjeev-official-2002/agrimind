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

def _col_match(a, b) -> bool:
    a, b = [_num(x) for x in a], [_num(x) for x in b]
    if len(a) != len(b):
        return False
    try:
        if any(x is None for x in a + b):
            raise ValueError()
        fa, fb = sorted(float(x) for x in a), sorted(float(x) for x in b)
        return all(math.isclose(x, y, rel_tol=0.005, abs_tol=0.06) for x, y in zip(fa, fb))
    except (TypeError, ValueError):
        return sorted(map(str, a)) == sorted(map(str, b))

def align_columns(got_df: pd.DataFrame, gold_df: pd.DataFrame):
    if got_df.shape[1] != gold_df.shape[1]:
        return None
    used, order = set(), []
    for j in range(gold_df.shape[1]):
        hit = next((i for i in range(got_df.shape[1])
                    if i not in used and _col_match(got_df.iloc[:, i], gold_df.iloc[:, j])), None)
        if hit is None:
            return None
        used.add(hit)
        order.append(hit)
    return got_df.iloc[:, order]

def df_to_tuples(df: pd.DataFrame):
    return [tuple(None if (v != v) else v for v in row) for row in df.itertuples(index=False, name=None)]

def score_outputs(questions: list, outputs: list) -> dict:
    out_map = {o["id"]: o for o in outputs}
    strict_all = relaxed_all = strict_data = relaxed_data = valid_sql = 0
    latencies = []
    failures = []

    for q in questions:
        qid = q["id"]
        diff = q["difficulty"]
        is_data = diff not in ("unsafe_blocked", "edge_empty")
        o = out_map[qid]
        status = o["status"]
        if o.get("latency_s") is not None:
            latencies.append(o["latency_s"])
        if status in ("ok", "empty"):
            valid_sql += 1

        if diff == "unsafe_blocked":
            ok_s = ok_r = (status == "blocked")
        elif diff == "edge_empty":
            ok_s = ok_r = (status == "empty")
        else:
            if status != "ok" or o.get("rows") is None:
                ok_s = ok_r = False
            else:
                got_rows = [tuple(r) for r in o["rows"]]
                gold_rows = [tuple(r) for r in q["gold_result"]]
                ordered = "ORDER BY" in (q.get("gold_sql") or "").upper()
                ok_s = rows_equal(got_rows, gold_rows, ordered=ordered)
                if ok_s:
                    ok_r = True
                else:
                    aligned = align_columns(pd.DataFrame(got_rows), pd.DataFrame(gold_rows))
                    ok_r = False if aligned is None else rows_equal(df_to_tuples(aligned), gold_rows, ordered=ordered)

        if ok_s:
            strict_all += 1
            if is_data:
                strict_data += 1
        if ok_r:
            relaxed_all += 1
            if is_data:
                relaxed_data += 1
        else:
            failures.append({
                "id": qid, "difficulty": diff, "question": q["question"],
                "status": status, "gen_sql": o.get("sql"), "reason": o.get("reason", "")
            })

    avg_lat = round(sum(latencies) / len(latencies), 1) if latencies else None
    return {
        "strict_all": strict_all, "relaxed_all": relaxed_all, "total": len(questions),
        "strict_data": strict_data, "relaxed_data": relaxed_data, "data_total": 40,
        "valid_sql": valid_sql, "avg_latency_s": avg_lat, "failures": failures
    }

def eval_run(tag: str, model: str = "llama3.1:8b", use_few_shot: bool = False, max_retries: int = 0, use_grounding: bool = False):
    questions = json.load(open("eval/sql_questions.json", encoding="utf-8"))
    outputs = []
    for idx, q in enumerate(questions, 1):
        qt0 = time.time()
        try:
            res = run_sql_agent(q["question"], model=model, use_few_shot=use_few_shot, max_retries=max_retries, use_grounding=use_grounding)
        except Exception as e:
            res = {"status": "error", "sql": None, "data": pd.DataFrame(), "reason": str(e)}
        lat = round(time.time() - qt0, 1)
        rows = None
        if res["status"] == "ok" and res.get("data") is not None:
            rows = [[_num(v) for v in r] for r in df_to_tuples(res["data"])]
        outputs.append({
            "id": q["id"], "difficulty": q["difficulty"], "status": res["status"],
            "sql": res.get("sql"), "reason": res.get("reason", ""), "rows": rows, "latency_s": lat
        })
        print(f"[{idx:02d}/{len(questions)}] {q['id']} -> {res['status']} ({lat}s)", flush=True)

    os.makedirs("reports", exist_ok=True)
    with open(f"reports/sql_outputs_{tag}.json", "w", encoding="utf-8") as fp:
        json.dump(outputs, fp, indent=2)
    stats = score_outputs(questions, outputs)
    print(f"\n=== {tag} ({model}) ===")
    print(f"Strict Overall:  {stats['strict_all']}/50 ({stats['strict_all']*2:.1f}%) | Data-Only: {stats['strict_data']}/40 ({stats['strict_data']*2.5:.1f}%)")
    print(f"Relaxed Overall: {stats['relaxed_all']}/50 ({stats['relaxed_all']*2:.1f}%) | Data-Only: {stats['relaxed_data']}/40 ({stats['relaxed_data']*2.5:.1f}%)")
    print(f"Valid SQL: {stats['valid_sql']}/50 ({stats['valid_sql']*2:.1f}%) | Avg Latency: {stats['avg_latency_s']}s")
    return stats

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "rescore_v0_v2"
    if cmd == "rescore_v0_v2":
        import duckdb
        con = duckdb.connect("agri.duckdb", read_only=True)
        qs = json.load(open("eval/sql_questions.json", encoding="utf-8"))
        for tag, fname in [("v0_baseline", "eval/v0_baseline_failures.json"), ("v1_fewshot", "eval/v1_fewshot_failures.json"), ("v2_retries", "eval/v2_retries_failures.json")]:
            fails = {f["id"]: f for f in json.load(open(fname, encoding="utf-8"))}
            outputs = []
            for q in qs:
                qid = q["id"]
                if qid not in fails:
                    st = "blocked" if q["difficulty"] == "unsafe_blocked" else ("empty" if q["difficulty"] == "edge_empty" else "ok")
                    outputs.append({"id": qid, "difficulty": q["difficulty"], "status": st, "sql": q["gold_sql"], "rows": q["gold_result"], "latency_s": None})
                else:
                    f = fails[qid]
                    rows = None
                    if f["status"] == "ok" and f.get("gen_sql"):
                        try:
                            df = con.execute(f["gen_sql"]).df()
                            rows = [[_num(v) for v in r] for r in df_to_tuples(df)]
                        except Exception:
                            pass
                    outputs.append({"id": qid, "difficulty": q["difficulty"], "status": f["status"], "sql": f.get("gen_sql"), "reason": f.get("reason", ""), "rows": rows, "latency_s": None})
            with open(f"reports/sql_outputs_{tag}.json", "w", encoding="utf-8") as fp:
                json.dump(outputs, fp, indent=2)
            st = score_outputs(qs, outputs)
            print(f"{tag:12s} | Strict: {st['strict_all']}/50 ({st['strict_all']*2:.1f}%) [Data {st['strict_data']}/40 ({st['strict_data']*2.5:.1f}%)] | Relaxed: {st['relaxed_all']}/50 ({st['relaxed_all']*2:.1f}%) [Data {st['relaxed_data']}/40 ({st['relaxed_data']*2.5:.1f}%)] | Valid SQL: {st['valid_sql']}/50")
    elif cmd == "v3a":
        eval_run("v3a_rules", use_few_shot=True, max_retries=2, use_grounding=False)
    elif cmd == "v3b":
        eval_run("v3b_grounding", use_few_shot=True, max_retries=2, use_grounding=True)
    elif cmd == "v4":
        eval_run("v4_coder", model="qwen2.5-coder:7b", use_few_shot=True, max_retries=2, use_grounding=True)

    elif cmd == "v3b_robustness":
        rob_qs = json.load(open("eval/sql_robustness.json", encoding="utf-8"))
        passed = 0
        for idx, q in enumerate(rob_qs, 1):
            res = run_sql_agent(q["question"], use_few_shot=True, max_retries=2, use_grounding=True)
            ok = False
            if res["status"] == "ok":
                got_rows = [[_num(v) for v in r] for r in df_to_tuples(res["data"])]
                ok = rows_equal([tuple(r) for r in got_rows], [tuple(r) for r in q["gold_result"]], ordered=False)
            passed += int(ok)
            print(f"[{idx}/8] {q['id']} -> {'PASS' if ok else 'FAIL'} [{res['status']}] | sql={res.get('sql')}")
        print(f"=== v3b_robustness RESULTS: {passed}/8 ({passed/8*100:.1f}%) ===")
