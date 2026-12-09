import re
import time
from src.forecasting.predict import forecast_price
from src.sql_agent.agent import run_sql_agent

COMMODITIES = ("onion", "potato", "tomato")
STATES = ("karnataka", "maharashtra", "tamil nadu")

FORECAST_RE = re.compile(r"\b(forecast|predict|prediction|projection|expected price|next month|future price|outlook)\b", re.I)
POLICY_RE = re.compile(
    r"\b(pm-?kisan|pmfby|fasal bima|kcc|kisan credit card|soil health card|shc|aif|agriculture infrastructure fund|msp|minimum support price|smam|subsidy|scheme|guideline|eligibility|installment|claim|premium|refund|grievance|npci|pfms|pfims)\b",
    re.I,
)
SQL_DATA_RE = re.compile(
    r"\b(price|prices|modal|min_price|max_price|arrival|arrivals|rainfall|rain|mandi|market|district|crop|commodity|horticulture|quintal|state)\b",
    re.I,
)
UNSAFE_SQL_RE = re.compile(r"\b(drop|delete|update|insert|alter|truncate|create table)\b", re.I)

_RAG_RETRIEVER = None


def _get_retriever():
    global _RAG_RETRIEVER
    if _RAG_RETRIEVER is None:
        from src.rag.retrieve import Retriever
        _RAG_RETRIEVER = Retriever("c300")
    return _RAG_RETRIEVER


def _extract_forecast_args(q: str) -> tuple[str | None, str | None, int]:
    ql = q.lower()
    com = next((c.title() for c in COMMODITIES if c in ql), None)
    st = next((s.title() for s in STATES if s in ql), None)
    m = re.search(r"\b([1-6])\s*(?:month|months|mo)\b", ql)
    h = int(m.group(1)) if m else 1
    return com, st, h


def route_query(question: str) -> dict:
    q = (question or "").strip()
    if not q:
        return {"route": "out_of_scope", "reason": "Empty query."}

    if UNSAFE_SQL_RE.search(q):
        return {"route": "sql", "reason": "Destructive database intent routed to SQL safety guardrail."}

    if POLICY_RE.search(q):
        return {"route": "rag", "reason": "Matched agricultural policy / government scheme domain."}

    if FORECAST_RE.search(q):
        com, st, h = _extract_forecast_args(q)
        if com and st:
            return {"route": "forecast", "commodity": com, "state": st, "horizon_months": h, "reason": "Matched horticulture price forecast query."}
        if any(c in q.lower() for c in COMMODITIES) or any(s in q.lower() for s in STATES):
            return {"route": "forecast", "commodity": com, "state": st, "horizon_months": h, "reason": "Incomplete forecast parameters."}

    if SQL_DATA_RE.search(q) or any(c in q.lower() for c in COMMODITIES) or any(s in q.lower() for s in STATES):
        return {"route": "sql", "reason": "Matched historical mandi price / rainfall warehouse domain."}

    return {"route": "out_of_scope", "reason": "Query outside AgriMind market, forecast, and policy scope."}


def ask_agrimind(question: str, retriever=None) -> dict:
    t0 = time.perf_counter()
    decision = route_query(question)
    route = decision["route"]

    if route == "out_of_scope":
        return {
            "route": "out_of_scope",
            "status": "abstained",
            "answer": "I can only help with Indian mandi market prices, rainfall history, horticulture price forecasts (Onion, Potato, Tomato), and verified Indian agricultural scheme guidelines.",
            "reason": decision["reason"],
            "latency_s": round(time.perf_counter() - t0, 3),
        }

    if route == "forecast":
        com, st, h = decision.get("commodity"), decision.get("state"), decision.get("horizon_months", 1)
        if not com or not st:
            return {
                "route": "forecast",
                "status": "clarification_needed",
                "answer": "Please specify both a commodity (Onion, Potato, or Tomato) and a state (Karnataka, Maharashtra, or Tamil Nadu) for price forecasting.",
                "latency_s": round(time.perf_counter() - t0, 3),
            }
        fc = forecast_price(com, st, horizon_months=h)
        if fc.get("status") != "ok":
            return {"route": "forecast", "status": fc.get("status"), "answer": fc.get("reason", "Forecast unavailable."), "details": fc, "latency_s": round(time.perf_counter() - t0, 3)}
        note = f" ({fc['confidence_note']})" if "confidence_note" in fc else ""
        ans = (
            f"Forecast for {fc['commodity']} in {fc['state']} ({fc['target_month']}, +{fc['horizon_months']}m via {fc['model']}): "
            f"Rs.{fc['predicted_price']}/quintal [80% empirical interval: Rs.{fc['p10']} - Rs.{fc['p90']}]{note}."
        )
        return {"route": "forecast", "status": "ok", "answer": ans, "details": fc, "latency_s": round(time.perf_counter() - t0, 3)}

    if route == "sql":
        res = run_sql_agent(question)
        df = res.get("data")
        rows = df.head(20).to_dict(orient="records") if df is not None and not df.empty else []
        if res.get("status") == "ok":
            ans = f"Executed read-only SQL query returning {len(df)} row(s)."
        elif res.get("status") == "blocked":
            ans = f"Blocked unsafe query: {res.get('reason', 'Only read-only SELECT queries are permitted.')}"
        else:
            ans = f"SQL status ({res.get('status')}): {res.get('reason', 'No matching rows returned.')}"
        return {
            "route": "sql",
            "status": res.get("status"),
            "answer": ans,
            "sql": res.get("sql", ""),
            "rows": rows,
            "row_count": 0 if df is None else int(len(df)),
            "reason": res.get("reason", ""),
            "latency_s": round(time.perf_counter() - t0, 3),
        }

    # route == "rag"
    from src.rag.answer import answer_with_rag
    ret = retriever if retriever is not None else _get_retriever()
    rag_res = answer_with_rag(question, ret, thresh=0.0)
    return {
        "route": "rag",
        "status": rag_res.get("status"),
        "answer": rag_res.get("answer"),
        "sources": rag_res.get("sources", []),
        "top_score": rag_res.get("top_score"),
        "reason": rag_res.get("reason", ""),
        "latency_s": round(time.perf_counter() - t0, 3),
    }
