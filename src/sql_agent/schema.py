import duckdb

SCHEMA_NOTES = """NOTES:
- fact_prices has one row per market, commodity, variety, grade and day. Covers 2021-01-01 to 2025-10-31: Karnataka and Maharashtra for the whole period, Tamil Nadu only from late 2023 (Potato from mid 2024). Commodities: Tomato, Onion, Potato.
- min_price, max_price, modal_price are INR per quintal. arrival_qty is in tonnes and is stored on fact_prices; Tamil Nadu quantities are very small per entry, so do not compare arrivals across states. arrival_qty repeats across variety rows; never SUM it directly without aggregating per market-day first.
- "records", "entries", "reports", "rows" means COUNT(*). "days" means COUNT(DISTINCT f.price_date). "markets" means COUNT(DISTINCT l.market).
- Select the label column first (commodity, state, market, district, year, month), then the numeric columns, in the order the question mentions them.
- is_outlier = TRUE marks suspicious prices. For price statistics (average, min, max, median, rankings, comparisons) add AND NOT f.is_outlier. For counting rows, markets or days, do not filter.
- Join fact_prices to dim_commodity on commodity_id and to dim_location on location_id.
- fact_rainfall has ONLY: state, year, month, rain_mm. It has no location_id or district, so never join it to dim_location. To combine with prices, aggregate prices by f's state (via dim_location), YEAR(price_date), MONTH(price_date), then join on state, year and month.
- Use ROUND(..., 2) for averages and numeric statistics.
- If no data matches (for example Tamil Nadu before late 2023), the query should still run; never invent values.
- Only read-only SELECT / WITH queries are permitted; any DDL/DML (DROP, DELETE, UPDATE, INSERT, ALTER, CREATE) is strictly blocked.
"""

def get_schema_prompt(db_path: str = "agri.duckdb") -> str:
    con = duckdb.connect(db_path, read_only=True)
    tables = [r[0] for r in con.execute("SHOW TABLES").fetchall()]
    lines = ["=== AGRI.DUCKDB SCHEMA ==="]
    for t in tables:
        cnt = con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        cols = con.execute(f"DESCRIBE {t}").fetchall()
        col_str = ", ".join(f"{c[0]} ({c[1]})" for c in cols)
        lines.append(f"Table: {t} [rows={cnt:,}]\n  Columns: {col_str}")
    lines.append("\n" + SCHEMA_NOTES.strip())
    return "\n".join(lines)

if __name__ == "__main__":
    print(get_schema_prompt())
