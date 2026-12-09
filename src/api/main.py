import collections
import logging
import time
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field, field_validator
from src.router.router import ask_agrimind

logger = logging.getLogger("agrimind.api")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

app = FastAPI(title="AgriMind API", version="1.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:8000", "http://localhost:8000"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

UI_PATH = Path(__file__).resolve().parents[2] / "app" / "index.html"
RATE_LIMIT_MAX = 30
RATE_LIMIT_WINDOW_S = 60.0
_REQUEST_LOG: dict[str, collections.deque[float]] = collections.defaultdict(collections.deque)


def reset_rate_limiter() -> None:
    _REQUEST_LOG.clear()


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)

    @field_validator("question")
    @classmethod
    def must_not_be_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Question must not be empty or whitespace.")
        return v.strip()


@app.middleware("http")
async def rate_limit_and_log(request: Request, call_next):
    if request.url.path == "/ask":
        ip = request.client.host if request.client else "unknown"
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
        logger.info("route=%s status=%s latency_s=%s", res.get("route"), res.get("status"), res.get("latency_s"))
        return res
    except Exception:
        logger.exception("Unhandled error while processing /ask")
        raise HTTPException(status_code=500, detail="Internal processing error. Please rephrase and try again.")
