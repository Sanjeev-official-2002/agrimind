from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from src.router.router import ask_agrimind

app = FastAPI(title="AgriMind API", version="1.0.0")
UI_PATH = Path(__file__).resolve().parents[2] / "app" / "index.html"


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "agrimind", "rag_config": "c300", "rag_thresh": 0.0}


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return UI_PATH.read_text(encoding="utf-8")


@app.post("/ask")
def ask(req: AskRequest) -> dict:
    return ask_agrimind(req.question)
