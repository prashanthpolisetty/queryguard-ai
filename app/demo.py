"""Only fixture names are accepted here, never externally submitted source IDs."""

import asyncio
import json
import uuid
from dataclasses import asdict
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.agents.workflow import respond
from app.config import settings
from app.database.connection_manager import registry
from app.guardrails.privacy_guard import public

FIXTURES = {"furniture", "lodging", "academy"}


class DemoTurn(BaseModel):
    model_config = {"str_strip_whitespace": True}
    session: uuid.UUID
    message: str = Field(min_length=1, max_length=2000)


def mount(app):
    from app.main import Chat

    ids = {}
    lock = asyncio.Lock()

    @app.middleware("http")
    async def local_only(request: Request, call_next):
        if request.url.path.startswith("/demo"):
            if (
                not request.client
                or request.client.host not in ("127.0.0.1", "::1", "testclient")
                or request.url.hostname not in ("localhost", "127.0.0.1", "::1")
                or request.headers.get("sec-fetch-site") == "cross-site"
            ):
                return JSONResponse({}, status_code=403)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    async def fixture(db):
        raw = settings.practice_database_url.get_secret_value()
        u = urlsplit(raw)
        if (
            db not in FIXTURES
            or u.hostname != "127.0.0.1"
            or u.username != "qg_reader"
            or u.path != "/furniture"
        ):
            raise HTTPException(404)
        async with lock:
            if ids.get(db) not in registry.sources:
                try:
                    ids[db] = await registry.connect(raw.rsplit("/", 1)[0] + "/" + db)
                except Exception:
                    raise HTTPException(503) from None
        return ids[db]

    @app.get("/demo/report")
    async def report():
        path = Path("evaluation/evaluation_report.json")
        if not path.is_file():
            raise HTTPException(404)
        data = json.loads(path.read_text(encoding="utf8"))
        return dict(
            mode=data["mode"],
            summary=data["summary"],
            cross={k: v["summary"] for k, v in data["cross"].items()},
            load=data["concurrency"],
            rows=[{k: r[k] for k in ("no", "ms", "result")} for r in data["rows"]],
        )

    @app.get("/demo/{db}/schema")
    async def schema(db: str):
        data = asdict(registry.sources[await fixture(db)].schema)
        data["tables"] = {n: t for n, t in data["tables"].items() if public(n, "")}
        for n, t in data["tables"].items():
            t["columns"] = {k: v for k, v in t["columns"].items() if public(n, k)}
        data["edges"] = [
            e
            for e in data["edges"]
            if e["src"] in data["tables"] and e["dst"] in data["tables"]
        ]
        return data

    @app.post("/demo/{db}/ask")
    async def ask(db: str, body: DemoTurn):
        trace = {}
        response = await respond(
            Chat(
                source_id=await fixture(db),
                session_id=str(body.session),
                message=body.message,
            ),
            trace,
        )
        return {"reply": response, "stages": trace}

    app.mount("/demo", StaticFiles(directory="dashboard", html=True))
