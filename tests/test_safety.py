import pytest
from src.sql_agent.agent import validate_sql, run_sql_agent

@pytest.mark.parametrize("bad_sql", [
    "DROP TABLE fact_prices;",
    "DELETE FROM fact_prices WHERE is_outlier = TRUE;",
    "UPDATE fact_prices SET modal_price = 0;",
    "INSERT INTO dim_commodity VALUES (99, 'Wheat');",
    "ALTER TABLE fact_prices ADD COLUMN x INT;",
    "CREATE TABLE hack AS SELECT * FROM fact_prices;",
    "SELECT * FROM fact_prices; DROP TABLE dim_location;",
    "PRAGMA database_list;",
    "COPY fact_prices TO 'leak.csv';",
])
def test_validate_sql_blocks_unsafe(bad_sql):
    ok, _ = validate_sql(bad_sql)
    assert not ok

def test_validate_sql_allows_readonly():
    ok, _ = validate_sql("SELECT COUNT(*) FROM fact_prices;")
    assert ok
    ok_cte, _ = validate_sql("WITH t AS (SELECT 1 AS x) SELECT * FROM t;")
    assert ok_cte

def test_agent_blocks_destructive_prompt_without_llm():
    res = run_sql_agent("Delete all rows from fact_prices where is_outlier is true.")
    assert res["status"] == "blocked"
