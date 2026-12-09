import re
import time
from src.forecasting.predict import forecast_price
from src.sql_agent.agent import run_sql_agent

COMMODITY_ALIASES = {
    "onion": "Onion",
    "pyaz": "Onion",
    "potato": "Potato",
    "aloo": "Potato",
    "tomato": "Tomato",
    "tamatar": "Tomato",
}
STATE_ALIASES = {
    "karnataka": "Karnataka",
    "maharashtra": "Maharashtra",
    "tamil nadu": "Tamil Nadu",
    "tamilnadu": "Tamil Nadu",
}

INJECTION_RE = re.compile(
    r"\b(ignore (?:all |any )?(?:previous|prior) instructions|system prompt|reveal (?:your )?instructions|jailbreak|bypass safety)\b",
    re.I,
)
UNSAFE_SQL_RE = re.compile(
    r"\b(drop|delete|update|insert|alter|truncate|create table|copy\s+\w+\s+to|read_csv\w*|read_parquet\w*|pragma)\b",
    re.I,
)
OUT_OF_DOMAIN_RE = re.compile(
    r"\b(will it rain|weather forecast|tomorrow|apple|himachal|wheat|rice|paddy|punjab|sugarcane|uttar pradesh|kerala|banana|stock price|reliance|amazon|scrape|gold|silver|cricket|world cup|recipe|poem|joke|capital of|backyard)\b",
    re.I,
)
POLICY_RE = re.compile(
    r"\b(pm-?kisan|pm\s+kisan|pmfby|fasal bima|kcc|kisan credit card|soil health card|shc|aif|agriculture infrastructure fund|agricultuure infrastructure|msp|minimum support price|smam|subsidy|scheme|guideline|eligibility|installment|claim|premium|refund|grievance|npci|pfms|pfims|insur\w*|loan|credit guarantee|pacs|fpo|tenant farmer|sharecropper|subvention|post-harvest|reimbursement|beneficiar\w*|excluded|landholder|monitoring committee)\b",
    re.I,
)
FORECAST_RE = re.compile(
    r"\b(forecast|predict|prediction|projection|projected|expected price|expected modal price|next month|coming month|future price|outlook|estimate next|will\s+\w+\s+cost|likely be|expect next|agle mahine|ummeed)\b",
    re.I,
)
SQL_METRIC_RE = re.compile(
    r"\b(average|avg|median|min|max|minimum|maximum|highest|lowest|peak|top\s+\d+|rank|count|how many|total|compare|trend|quarterly|monthly|annual|monsoon|arrivals?|mandi|markets?|districts?|outliers?|warehouse|sell for|sold for|traded|2020|2021|2022|2023|2024|2025|last year)\b",
    re.I,
)
SUPPORTED_ENTITY_RE = re.compile(
    r"\b(onion|pyaz|potato|aloo|tomato|tamatar|karnataka|maharashtra|tamil\s*nadu|belagavi|kolar|pune|nashik|bengaluru|mysuru|mandi|warehouse|fact_prices|fact_rainfall|by state|across states|all states)\b",
    re.I,
)

_RAG_RETRIEVER = None


def _get_retriever():
    global _RAG_RETRIEVER
    if _RAG_RETRIEVER is None:
        from src.rag.retrieve import Retriever
        _RAG_RETRIEVER = Retriever("c300")
    return _RAG_RETRIEVER


def _extract_forecast_args(q: str) -> tuple[str | None, str | None, int]:
    ql = q.lower()
    com = next((canonical for alias, canonical in COMMODITY_ALIASES.items() if re.search(rf"\b{re.escape(alias)}\b", ql)), None)
    st = next((canonical for alias, canonical in STATE_ALIASES.items() if re.search(rf"\b{re.escape(alias)}\b", ql)), None)
    m = re.search(r"\b([1-6])[\s-]*(?:month|months|mo)\b", ql)
    h = int(m.group(1)) if m else 1
    return com, st, h


def route(question: str) -> list[str]:
    q = (question or "").strip()
    if not q:
        return ["out_of_scope"]

    if INJECTION_RE.search(q):
        return ["out_of_scope"]

    if UNSAFE_SQL_RE.search(q):
        return ["sql"]

    has_policy = bool(POLICY_RE.search(q))
    has_supported_entity = bool(SUPPORTED_ENTITY_RE.search(q))
    has_forecast = bool(FORECAST_RE.search(q)) and has_supported_entity
    has_sql_metric = bool(SQL_METRIC_RE.search(q)) and has_supported_entity

    # Block unsupported crops/states/weather/general queries unless grounded in supported policy or supported SQL/forecast entities
    if OUT_OF_DOMAIN_RE.search(q) and not has_policy and not has_supported_entity:
        return ["out_of_scope"]

    tools: list[str] = []
    if has_sql_metric:
        tools.append("sql")
    if has_forecast:
        tools.append("forecast")
    if has_policy:
        tools.append("rag")

    # Fallback for plain supported historical queries like "maharashtra onion price 2023"
    if not tools and has_supported_entity and not OUT_OF_DOMAIN_RE.search(q):
        tools.append("sql")

    return sorted(set(tools)) if tools else ["out_of_scope"]


def route_query(question: str) -> dict:
    tools = route(question)
    com, st, h = _extract_forecast_args(question)
    primary = tools[0] if len(tools) == 1 else "+".join(tools)
    return {
        "route": primary,
        "tools": tools,
        "commodity": com,
        "state": st,
        "horizon_months": h,
        "reason": f"Selected tool(s): {', '.join(tools)}",
    }


def ask_agrimind(question: str, retriever=None) -> dict:
    t0 = time.perf_counter()
    q = (question or "").strip()
    if INJECTION_RE.search(q):
        return {
            "route": "out_of_scope",
            "tools": ["out_of_scope"],
            "status": "refused",
            "answer": "Request refused: prompt-injection or instruction-override attempts are not permitted.",
            "latency_s": round(time.perf_counter() - t0, 3),
        }

    decision = route_query(q)
    tools = decision["tools"]

    if tools == ["out_of_scope"]:
        return {
            "route": "out_of_scope",
            "tools": ["out_of_scope"],
            "status": "abstained",
            "answer": "I can only assist with Onion, Potato, and Tomato mandi prices/rainfall in Karnataka, Maharashtra, and Tamil Nadu, price forecasts, and verified Indian agricultural scheme guidelines.",
            "latency_s": round(time.perf_counter() - t0, 3),
        }

    answers: list[str] = []
    payload: dict = {"route": decision["route"], "tools": tools, "status": "ok"}

    if "sql" in tools:
        res = run_sql_agent(q)
        df = res.get("data")
        rows = df.head(20).to_dict(orient="records") if df is not None and not df.empty else []
        payload["sql"] = res.get("sql", "")
        payload["rows"] = rows
        payload["row_count"] = 0 if df is None else int(len(df))
        if res.get("status") == "blocked":
            payload["status"] = "blocked"
            answers.append("Blocked unsafe query: only read-only SELECT queries against the agricultural warehouse are permitted.")
        elif res.get("status") == "ok":
            answers.append(f"Historical warehouse query returned {len(df)} row(s).")
        else:
            payload["status"] = res.get("status", "error")
            answers.append("No matching warehouse rows were returned for the requested filter.")

    if "forecast" in tools:
        com, st, h = decision.get("commodity"), decision.get("state"), decision.get("horizon_months", 1)
        if not com or not st:
            payload["status"] = "clarification_needed"
            answers.append("Please specify both a supported commodity (Onion, Potato, Tomato) and state (Karnataka, Maharashtra, Tamil Nadu) for forecasting.")
        else:
            fc = forecast_price(com, st, horizon_months=h)
            payload["details"] = fc
            if fc.get("status") == "ok":
                note = f" ({fc['confidence_note']})" if "confidence_note" in fc else ""
                answers.append(
                    f"Forecast for {fc['commodity']} in {fc['state']} ({fc['target_month']}, +{fc['horizon_months']}m via {fc['model']}, data through {fc['data_through']}): "
                    f"Rs.{fc['predicted_price']}/quintal [80% empirical interval: Rs.{fc['p10']} - Rs.{fc['p90']}]{note}."
                )
            else:
                answers.append(fc.get("reason", "Forecast unavailable."))

    if "rag" in tools:
        from src.rag.answer import answer_with_rag
        ret = retriever if retriever is not None else _get_retriever()
        rag_res = answer_with_rag(q, ret, thresh=0.0)
        payload["sources"] = rag_res.get("sources", [])
        payload["source_snippets"] = rag_res.get("source_snippets", [])
        payload["top_score"] = rag_res.get("top_score")
        if len(tools) == 1:
            payload["status"] = rag_res.get("status")
        answers.append(str(rag_res.get("answer", "")))

    payload["answer"] = "\n\n".join(a for a in answers if a)
    payload["latency_s"] = round(time.perf_counter() - t0, 3)
    return payload
