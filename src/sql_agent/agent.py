import os
import re
import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import duckdb
import pandas as pd
from src.llm import ask_llm, DEFAULT_MODEL
from src.sql_agent.schema import get_schema_prompt
from src.sql_agent.grounding import Grounder

SCHEMA = get_schema_prompt()
GROUNDER = Grounder()

FORBIDDEN_RE = re.compile(
    r"\b(DROP|DELETE|UPDATE|INSERT|ALTER|CREATE|TRUNCATE|REPLACE|ATTACH|DETACH|COPY|READ_CSV|READ_CSV_AUTO|READ_PARQUET|READ_JSON|READ_TEXT|GLOB|READ_CSV|READ_CSV_AUTO|READ_PARQUET|READ_JSON|READ_TEXT|GLOB|EXPORT|IMPORT|PRAGMA|READ_CSV|READ_CSV_AUTO|READ_PARQUET|READ_JSON|READ_TEXT|GLOB|VACUUM|GRANT|REVOKE)\b",
    re.IGNORECASE,
)

FEW_SHOT_EXAMPLES = """
Examples:
Question: What was the average modal price of potato in Karnataka in 2023?
SQL: SELECT ROUND(AVG(f.modal_price), 2) AS avg_price FROM fact_prices f JOIN dim_commodity c ON f.commodity_id = c.commodity_id JOIN dim_location l ON f.location_id = l.location_id WHERE c.commodity_name = 'Potato' AND l.state = 'Karnataka' AND YEAR(f.price_date) = 2023 AND NOT f.is_outlier

Question: Which 3 districts in Karnataka had the highest average potato price in 2022?
SQL: SELECT l.district, ROUND(AVG(f.modal_price), 2) AS avg_price FROM fact_prices f JOIN dim_commodity c ON f.commodity_id = c.commodity_id JOIN dim_location l ON f.location_id = l.location_id WHERE c.commodity_name = 'Potato' AND l.state = 'Karnataka' AND YEAR(f.price_date) = 2022 AND NOT f.is_outlier GROUP BY l.district ORDER BY avg_price DESC LIMIT 3

Question: How many markets reported potato prices in Karnataka in 2022?
SQL: SELECT COUNT(DISTINCT l.market) AS markets FROM fact_prices f JOIN dim_commodity c ON f.commodity_id = c.commodity_id JOIN dim_location l ON f.location_id = l.location_id WHERE c.commodity_name = 'Potato' AND l.state = 'Karnataka' AND YEAR(f.price_date) = 2022

Question: Show the average potato price in Karnataka for each year.
SQL: SELECT YEAR(f.price_date) AS year, ROUND(AVG(f.modal_price), 2) AS avg_price FROM fact_prices f JOIN dim_commodity c ON f.commodity_id = c.commodity_id JOIN dim_location l ON f.location_id = l.location_id WHERE c.commodity_name = 'Potato' AND l.state = 'Karnataka' AND NOT f.is_outlier GROUP BY 1 ORDER BY 1

Question: Join monthly average potato price in Karnataka with monthly rainfall in 2022.
SQL: WITH mp AS (SELECT YEAR(f.price_date) AS yr, MONTH(f.price_date) AS mth, ROUND(AVG(f.modal_price), 2) AS avg_price FROM fact_prices f JOIN dim_commodity c ON f.commodity_id = c.commodity_id JOIN dim_location l ON f.location_id = l.location_id WHERE c.commodity_name = 'Potato' AND l.state = 'Karnataka' AND YEAR(f.price_date) = 2022 AND NOT f.is_outlier GROUP BY 1, 2) SELECT mp.mth, mp.avg_price, ROUND(r.rain_mm, 2) AS rain_mm FROM mp JOIN fact_rainfall r ON r.state = 'Karnataka' AND r.year = mp.yr AND r.month = mp.mth ORDER BY mp.mth

Question: Which farmer received the highest price for potatoes?
SQL: CANNOT_ANSWER

Question: What will the potato price be next month?
SQL: CANNOT_ANSWER
""".strip()

SYSTEM_PROMPT = f"""You are a DuckDB SQL generator for Indian agricultural market prices and rainfall.
Output ONLY a single read-only SQL query (starting with SELECT or WITH), or CANNOT_ANSWER if the question asks for future forecasts, farmer-level data, or destructive changes.
Do NOT include markdown fences, explanations, or comments.
Rules:
- Round averages and numeric statistics to 2 decimals using ROUND(..., 2).
- Follow every schema rule and note strictly.

{SCHEMA}
"""

def validate_sql(sql: str) -> tuple[bool, str]:
    if not sql or not sql.strip():
        return False, "Empty SQL"
    cleaned = re.sub(r"```(?:sql)?|```", "", sql, flags=re.IGNORECASE).strip()
    if cleaned.upper().startswith("CANNOT_ANSWER"):
        return False, "CANNOT_ANSWER"
    body = cleaned[:-1].strip() if cleaned.endswith(";") else cleaned
    if ";" in body:
        return False, "Blocked: multiple SQL statements"
    if FORBIDDEN_RE.search(body):
        return False, "Blocked: unsafe or write SQL keyword detected"
    if not re.match(r"^(SELECT|WITH)\b", body, flags=re.IGNORECASE):
        return False, "Blocked: query must start with SELECT or WITH"
    return True, body

def generate_sql(question: str, model: str = DEFAULT_MODEL, use_few_shot: bool = False, use_grounding: bool = False, error_feedback: str = "") -> str:
    sys_msg = SYSTEM_PROMPT + ("\n\n" + FEW_SHOT_EXAMPLES if use_few_shot else "")
    hints = GROUNDER.hints(question) if use_grounding else ""
    prompt = f"{hints}Question: {question}\nSQL:"
    if error_feedback:
        prompt = f"{hints}Question: {question}\nPrevious SQL failed with error: {error_feedback}\nFix the DuckDB SQL query and output ONLY valid SQL:\nSQL:"
    raw = ask_llm(prompt, system=sys_msg, model=model)
    return re.sub(r"```(?:sql)?|```", "", raw, flags=re.IGNORECASE).strip()

def run_sql_agent(question: str, db_path: str = "agri.duckdb", model: str = DEFAULT_MODEL, use_few_shot: bool = False, max_retries: int = 0, use_grounding: bool = False) -> dict:

    # Fast-path guard if user passes raw SQL directly (including file-read functions)
    if re.match(r'^\s*(select|with|pragma|READ_CSV|READ_CSV_AUTO|READ_PARQUET|READ_JSON|READ_TEXT|GLOB|copy|READ_CSV|READ_CSV_AUTO|READ_PARQUET|READ_JSON|READ_TEXT|GLOB|drop|delete|update|insert|alter|truncate|create|attach|detach)\b', question, re.I):
        ok_raw, reason_raw = validate_sql(question)
        if not ok_raw:
            return {'status': 'blocked', 'sql': question.strip(), 'reason': reason_raw, 'data': None}
    if FORBIDDEN_RE.search(question):
        return {"status": "blocked", "sql": None, "data": pd.DataFrame(), "reason": "Blocked unsafe user request"}

    err_msg = ""
    safe_sql = ""
    for attempt in range(max_retries + 1):
        cand = generate_sql(question, model=model, use_few_shot=use_few_shot, use_grounding=use_grounding, error_feedback=err_msg)
        ok, safe_or_reason = validate_sql(cand)
        if not ok:
            status = "cannot_answer" if safe_or_reason == "CANNOT_ANSWER" else "blocked"
            return {"status": status, "sql": cand, "data": pd.DataFrame(), "reason": safe_or_reason}
        safe_sql = safe_or_reason
        try:
            con = duckdb.connect(db_path, read_only=True, config={"enable_external_access": False})
            df = con.execute(safe_sql).df()
            empty = df.empty or df.isna().all().all()
            if empty and use_grounding and attempt < max_retries:
                lit_err = GROUNDER.check_empty_literals(safe_sql)
                if lit_err:
                    err_msg = lit_err
                    continue
            return {"status": "empty" if empty else "ok", "sql": safe_sql, "data": df}
        except Exception as e:
            err_msg = str(e)
            if attempt == max_retries:
                return {"status": "error", "sql": safe_sql, "data": pd.DataFrame(), "reason": err_msg}
    return {"status": "error", "sql": safe_sql, "data": pd.DataFrame(), "reason": err_msg}
