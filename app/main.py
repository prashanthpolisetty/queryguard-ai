import logging
from contextlib import asynccontextmanager
from contextvars import ContextVar

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, SecretStr

from app.agents.workflow import respond
from app.config import settings
from app.database.connection_manager import registry
from app.intelligence.context_manager import sessions

# Only a local test harness sets this request-local telemetry sink.
metrics = ContextVar("metrics", default=None)
for name in ("sqlalchemy", "sqlglot", "google_genai", "httpx", "httpcore", "langsmith"):
    logging.getLogger(name).setLevel(logging.CRITICAL)


@asynccontextmanager
async def lifespan(app):
    try:
        yield
    finally:
        sessions.items.clear()
        await registry.close()


app = FastAPI(
    title="QueryGuard AI",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)


class Connect(BaseModel):
    model_config = ConfigDict(extra="forbid")
    db_url: SecretStr = Field(min_length=1, max_length=4096)


class Chat(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    source_id: str = Field(min_length=1, max_length=200)
    session_id: str = Field(min_length=1, max_length=200)
    message: str = Field(min_length=1, max_length=2000)


class Answer(BaseModel):
    answer: str = Field(min_length=1, max_length=1000)
    handoff: bool = Field(strict=True)


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse({"detail": "Invalid request"}, status_code=422)


@app.post("/connect")
async def connect(body: Connect):
    try:
        return {"source_id": await registry.connect(body.db_url.get_secret_value())}
    except Exception:
        raise HTTPException(400, "Unable to connect") from None


@app.post("/chat", response_model=Answer)
async def chat(body: Chat):
    sink = metrics.get()
    return await respond(body, sink if sink is not None else {})


@app.get("/health")
async def health():
    return {"status": "ok"}


if settings.local and settings.enable_demo_dashboard:
    from app.demo import mount

    mount(app)
