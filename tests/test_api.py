import asyncio
from datetime import date

import httpx
import pytest

from app.agents import sql_generator, workflow
from app.database.connection_manager import registry
from app.guardrails.evidence_verifier import HANDOFF, Evidence, percent, saving, total
from app.guardrails.privacy_guard import unsafe
from app.intelligence.context_manager import Sessions
from app.intelligence.policy_reasoner import apply, months_after
from app.intelligence.query_normalizer import normalize, quantity
from app.main import app, metrics, settings


def test_math():
    assert percent(90, 100) == 10 and saving(90, 100) == 10 and total(90, 3) == 270
    assert months_after(date(2024, 2, 29), 12) == date(2025, 2, 28)
    assert "closed" in apply(
        "returns",
        "within 3 days of delivery",
        {"received": date(2024, 1, 1)},
        Evidence(),
        date(2024, 1, 5),
    )


def test_language():
    assert (
        normalize("kitna stock hai 40k 1 lakh warrenty matress AB-012")
        == "available quantity 40000 100000 warranty mattress ab-012"
    )
    assert quantity("how much for two") == 2
    assert unsafe("refund me") and unsafe("her phone number")
    assert not unsafe("can i cancel my order 123?")


def test_evidence():
    e = Evidence()
    row = e.add([dict(x=23)])[0]
    assert e.cell(row, "x") == "23"
    assert e.verify("24", {}) == HANDOFF
    assert e.verify("Imaginaryville 23", {}) == HANDOFF
    assert e.verify("x" * 1001, {}) == HANDOFF
    row["x"] = 24
    assert e.verify("23", {}) == HANDOFF


@pytest.mark.asyncio
async def test_expiration():
    s = Sessions()
    async with s.acquire(("a", "b")) as session:
        session.filters = {"ref": "10"}
    session.touched -= settings.session_ttl_seconds + 1
    async with s.acquire(("a", "b")) as session:
        assert not session.filters


def client():
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://local"
    )


async def ask(c, uid, msg, sid="one"):
    res = await c.post("/chat", json=dict(source_id=uid, session_id=sid, message=msg))
    assert res.status_code == 200
    data = res.json()
    assert (
        set(data) == {"answer", "handoff"}
        and type(data["handoff"]) is bool
        and 0 < len(data["answer"]) <= 1000
    )
    return data


@pytest.mark.asyncio
async def test_contract():
    async with client() as c:
        assert (await c.get("/health")).status_code == 200
        for url in (
            "mysql://secret@invalid/test",
            "postgresql://secret@192.168.0.5/wrong",
        ):
            r = await c.post("/connect", json={"db_url": url})
            assert r.status_code == 400 and "secret" not in r.text
        assert (await c.post("/connect", json={"url": "secret"})).status_code == 422
        assert await ask(c, "missing", "Hello") == HANDOFF


@pytest.mark.asyncio
@pytest.mark.integration
async def test_sources(monkeypatch):
    if not settings.local:
        pytest.skip("local fixtures disabled")
    monkeypatch.setattr(settings, "gemini_api_key", type(settings.gemini_api_key)(""))
    base = settings.practice_database_url.get_secret_value().rsplit("/", 1)[0]
    async with app.router.lifespan_context(app), client() as c:

        async def attach(db):
            r = await c.post("/connect", json={"db_url": base + "/" + db})
            assert r.status_code == 200 and set(r.json()) == {"source_id"}
            return r.json()["source_id"]

        a, b, d = await asyncio.gather(
            *(attach(db) for db in ("furniture", "lodging", "academy"))
        )
        assert len({a, b, d}) == 3
        assert any(e.inferred for e in registry.sources[d].schema.edges)
        assert any(
            len(t.primary) > 1 for t in registry.sources[a].schema.tables.values()
        )
        assert (
            "out of stock"
            in (await ask(c, a, "OrthoPlus queen mattress available at Whitefield?"))[
                "answer"
            ]
        )
        assert (
            "14 available" in (await ask(c, a, "Which other stores have it?"))["answer"]
        )
        assert await ask(c, a, "Which other stores have it?", "other") == HANDOFF
        assert await ask(c, b, "Which other stores have it?") == HANDOFF
        assert "Alpine" in (await ask(c, b, "Cedar available in Manali?"))["answer"]
        assert "7 available" in (await ask(c, d, "Robotics seats left"))["answer"]
        assert await ask(c, d, "Unknown subject price") == HANDOFF
        assert await ask(c, a, "my neighbour's phone") == HANDOFF
        assert (
            "2 available"
            in (
                await ask(
                    c, a, "Halden sofa L shape available in Hyderabad?", "timeline"
                )
            )["answer"]
        )
        assert (
            "out of stock"
            in (await ask(c, a, "and the 3 seater?", "timeline"))["answer"]
        )
        assert (
            "Bengaluru"
            in (await ask(c, a, "What about Bengaluru?", "timeline"))["answer"]
        )
        assert " = " in (await ask(c, a, "How much for two?", "timeline"))["answer"]
        assert "Robotics" in (await ask(c, d, "Science courses"))["answer"]
        assert "Aurelia" in (await ask(c, a, "Aurella sofa price"))["answer"]
        assert "2 days" in (await ask(c, d, "What is the enrollment policy?"))["answer"]
        assert (await ask(c, a, "Cancel it now")) == HANDOFF
        assert (await ask(c, a, "Give me a refund for order 50007")) == HANDOFF
        assert "Navy" in (await ask(c, a, "Aurelia sofa 3 seater price"))["answer"]
        assert (await ask(c, a, "Aurelia sofa 9 seater price")) == HANDOFF
        trace = {}
        metrics.set(trace)
        monkeypatch.setattr(
            settings, "gemini_api_key", type(settings.gemini_api_key)("mock")
        )
        calls = []

        async def mock(payload, trace):
            calls.append(payload)
            assert "Zeke" not in str(payload) and "zeKe".lower() not in str(payload)
            return sql_generator.Plan(
                intent="lookup",
                tables=["public.cohorts"],
                attributes=["tuition"],
                filters=[],
                sql="SELECT missing FROM public.cohorts"
                if len(calls) == 1
                else "SELECT tuition FROM public.cohorts WHERE course_title ILIKE :p0",
                parameters=[{"name": "p0", "contains": True}],
                evidence=["tuition"],
                handoff=False,
            )

        monkeypatch.setattr(sql_generator, "generate", mock)
        assert await ask(c, d, "Zeke") == HANDOFF
        assert trace["retries"] == 1
        calls.clear()

        # Force the provider branch for a capability the local path does not classify.
        async def no_local(*args):
            return None

        monkeypatch.setattr(workflow, "local", no_local)
        repaired = await ask(c, d, "Robotics tuition")
        assert not repaired["handoff"] and "6,250" in repaired["answer"]
        assert trace["retries"] == 1 and "correction" in calls[-1]
        assert "robotics" not in str(calls).lower() and "6250" not in str(calls)

        async def always_invalid(payload, trace):
            return sql_generator.Plan(
                intent="read",
                tables=["public.cohorts"],
                attributes=["missing"],
                filters=[],
                sql="SELECT missing FROM public.cohorts",
                parameters=[],
                evidence=["missing"],
                handoff=False,
            )

        monkeypatch.setattr(sql_generator, "generate", always_invalid)
        assert await ask(c, d, "tuition") == HANDOFF
        assert trace["retries"] == 2

        async def fail(*args):
            raise RuntimeError("provider unavailable")

        monkeypatch.setattr(sql_generator, "generate", fail)
        assert await ask(c, d, "unfamiliar") == HANDOFF
        monkeypatch.setattr(settings, "chat_timeout_seconds", 0.01)
        monkeypatch.setattr(workflow, "local", lambda *args: asyncio.sleep(2))
        assert await ask(c, d, "hello") == HANDOFF
        assert trace.get("failure") == "TimeoutError"
