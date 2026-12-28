import asyncio
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context

from app.agents.answer_generator import local
from app.agents.sql_generator import fallback
from app.config import settings
from app.database.connection_manager import registry
from app.database.query_executor import Reader
from app.guardrails.evidence_verifier import HANDOFF, Evidence
from app.guardrails.privacy_guard import unsafe
from app.intelligence.context_manager import sessions
from app.intelligence.query_normalizer import normalize, topic


class Turn(TypedDict, total=False):
    message: str
    intent: str
    reader: Reader
    evidence: Evidence
    tables: list[str]
    prior: dict
    candidate: tuple | None
    response: dict


async def classify(state: Turn):
    s = normalize(state["message"])
    kind = "unsafe" if unsafe(s) else topic(s)
    state["reader"].trace["intent"] = kind
    return {"message": s, "intent": kind}


async def retrieve(state: Turn):
    reader = state["reader"]
    tables = reader.schema.select(state["message"])
    reader.trace["tables"] = len(tables)
    result = await local(
        reader,
        state["message"],
        state["intent"],
        state["prior"],
        state["evidence"],
        tables,
    )
    return {"tables": tables, "candidate": result}


async def plan(state: Turn):
    reader = state["reader"]
    result = await fallback(
        reader, state["message"], state["tables"], state["evidence"], state["prior"]
    )
    return {"candidate": result}


async def verify(state: Turn):
    if not state.get("candidate"):
        return {"response": HANDOFF}
    answer, _ = state["candidate"]
    return {"response": state["evidence"].verify(answer, state["reader"].trace)}


builder = StateGraph(Turn)
for fn in (classify, retrieve, plan, verify):
    builder.add_node(fn)
builder.add_edge(START, "classify")
builder.add_conditional_edges(
    "classify", lambda s: "verify" if s["intent"] == "unsafe" else "retrieve"
)
builder.add_conditional_edges(
    "retrieve", lambda s: "verify" if s["candidate"] else "plan"
)
builder.add_edge("plan", "verify")
builder.add_edge("verify", END)
graph = builder.compile()


async def respond(request, trace):
    trace.update(
        intent="unknown",
        tables=0,
        generated=False,
        validated=False,
        database_ms=0,
        retries=0,
        coverage=0,
        tokens=0,
    )
    try:
        async with asyncio.timeout(settings.chat_timeout_seconds):
            reader = Reader(registry.sources[request.source_id], trace)
            async with sessions.acquire(
                (request.source_id, request.session_id)
            ) as session:
                with tracing_context(enabled=False):
                    turn = await graph.ainvoke(
                        Turn(
                            message=request.message,
                            reader=reader,
                            evidence=Evidence(),
                            prior=session.filters,
                        )
                    )
                if not turn["response"]["handoff"]:
                    session.filters = turn["candidate"][1]
                return turn["response"]
    except Exception as exc:
        trace["failure"] = type(exc).__name__
        return HANDOFF
