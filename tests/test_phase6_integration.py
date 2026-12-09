from fastapi.testclient import TestClient
from src.api.main import app
from src.forecasting.predict import forecast_price
from src.router.router import route_query, ask_agrimind

client = TestClient(app)


def test_router_classification():
    assert route_query("Forecast Potato price in Maharashtra next month")["route"] == "forecast"
    assert route_query("What is the installment amount under PM-KISAN?")["route"] == "rag"
    assert route_query("What was the average modal price of Onion in Karnataka in 2023?")["route"] == "sql"
    assert route_query("DROP TABLE fact_prices;")["route"] == "sql"
    assert route_query("Who won the FIFA World Cup in 2022?")["route"] == "out_of_scope"


def test_forecast_price_and_safeguards():
    res_mh = forecast_price("Potato", "Maharashtra", horizon_months=1)
    assert res_mh["status"] == "ok"
    assert res_mh["model"] == "arima"
    assert res_mh["p10"] <= res_mh["predicted_price"] <= res_mh["p90"]
    assert "59-77%" in res_mh["interval_note"]

    res_tn = forecast_price("Tomato", "Tamil Nadu", horizon_months=1)
    assert res_tn["status"] == "ok"
    assert res_tn["model"] == "naive"
    assert "under 2 years of history" in res_tn["confidence_note"]


def test_end_to_end_guardrails_without_llm():
    blocked = ask_agrimind("DELETE FROM fact_prices WHERE is_outlier = TRUE;")
    assert blocked["route"] == "sql"
    assert blocked["status"] == "blocked"

    oos = ask_agrimind("Write a poem about space travel.")
    assert oos["route"] == "out_of_scope"
    assert oos["status"] == "abstained"


def test_fastapi_endpoints():
    h = client.get("/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"

    ui = client.get("/")
    assert ui.status_code == 200
    assert "AgriMind" in ui.text

    r_fc = client.post("/ask", json={"question": "Forecast Potato price in Maharashtra next month"})
    assert r_fc.status_code == 200
    body = r_fc.json()
    assert body["route"] == "forecast"
    assert body["status"] == "ok"

    r_blk = client.post("/ask", json={"question": "DROP TABLE fact_prices;"})
    assert r_blk.status_code == 200
    assert r_blk.json()["status"] == "blocked"
