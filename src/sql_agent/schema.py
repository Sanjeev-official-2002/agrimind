import duckdb

SCHEMA_NOTES = """NOTES:
- fact_prices covers 2021-01-01 to 2025-10-31 across 3 states (Karnataka, Maharashtra, Tamil Nadu) and 3 commodities (Tomato, Onion, Potato).
- Tamil Nadu history starts in late 2023 (no data for 2021 or 2022) and its arrival_qty reflects small lot-level entries (median 0.39 tonnes); avoid cross-state arrival comparisons involving Tamil Nadu without noting unit granularity.
- Price columns (min_price, max_price, modal_price) are in INR per quintal (100 kg); arrival_qty is in tonnes.
- Always join fact_prices to dim_commodity (on commodity_id) and dim_location (on location_id) when filtering by commodity, state, district, or market.
- fact_rainfall stores state-level monthly rainfall (rain_mm) from Open-Meteo single-coordinate state proxies (year, month, state).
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
