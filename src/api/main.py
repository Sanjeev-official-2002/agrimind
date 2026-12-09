import os
import collections
import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field, field_validator
from src.router.router import ask_agrimind

logger = logging.getLogger("agrimind.api")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

app = FastAPI(title="AgriMind API", version="1.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:8000", "http://localhost:8000"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

ROOT_DIR = Path(__file__).resolve().parents[2]
UI_PATH = ROOT_DIR / "app" / "index.html"
FEEDBACK_LOG = ROOT_DIR / "logs" / "routing_feedback.jsonl"
RATE_LIMIT_MAX = 30
RATE_LIMIT_WINDOW_S = 60.0
_REQUEST_LOG: dict[str, collections.deque[float]] = collections.defaultdict(collections.deque)


def reset_rate_limiter() -> None:
    _REQUEST_LOG.clear()


def _client_ip(request: Request) -> str:
    hops = [h.strip() for h in request.headers.get("x-forwarded-for", "").split(",") if h.strip()]
    n = int(os.getenv("TRUSTED_PROXY_HOPS", "1"))
    return hops[-n] if len(hops) >= n else (request.client.host if request.client else "unknown")


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)

    @field_validator("question")
    @classmethod
    def must_not_be_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Question must not be empty or whitespace.")
        return v.strip()


class FeedbackRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)
    route: str = Field(..., min_length=1, max_length=64)
    rating: int = Field(..., ge=-1, le=1)
    comment: str = Field(default="", max_length=300)


@app.middleware("http")
async def rate_limit_and_log(request: Request, call_next):
    if request.url.path == "/ask":
        ip = _client_ip(request)
        now = time.monotonic()
        dq = _REQUEST_LOG[ip]
        while dq and (now - dq[0]) > RATE_LIMIT_WINDOW_S:
            dq.popleft()
        if len(dq) >= RATE_LIMIT_MAX:
            return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded. Please try again shortly."})
        dq.append(now)

    t0 = time.perf_counter()
    response = await call_next(request)
    elapsed = round(time.perf_counter() - t0, 3)
    logger.info("path=%s status=%s latency_s=%s", request.url.path, response.status_code, elapsed)
    return response


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "agrimind", "rag_config": "c300", "rag_thresh": 0.0, "data_through": "Oct 2025"}


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return UI_PATH.read_text(encoding="utf-8")


@app.post("/ask")
def ask(req: AskRequest) -> dict:
    try:
        res = ask_agrimind(req.question)
        logger.info("route=%s tools=%s status=%s latency_s=%s", res.get("route"), res.get("tools"), res.get("status"), res.get("latency_s"))
        return res
    except Exception:
        logger.exception("Unhandled error while processing /ask")
        raise HTTPException(status_code=500, detail="Internal processing error. Please rephrase and try again.")


@app.post("/feedback")
def feedback(req: FeedbackRequest) -> dict:
    FEEDBACK_LOG.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "question": req.question,
        "route": req.route,
        "rating": req.rating,
        "comment": req.comment,
    }
    with open(FEEDBACK_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    return {"status": "logged"}
