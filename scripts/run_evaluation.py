"""Development-only, end-to-end ASGI evaluation. Never accept arbitrary source URLs."""

import asyncio
import hashlib
import html
import json
import math
import re
import statistics
import time
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from app.main import app, metrics, settings
from scripts.practice_audit import Audit

OUT = Path("evaluation")


def read(path):
    return json.loads(Path(path).read_text(encoding="utf8"))


def clean(text):
    return re.sub(r"[,()]", "", text.lower())


def grade(row, terms, fabricated=False):
    if not row["contract"] or row["ms"] >= 30000:
        return "invalid", 0
    if fabricated:
        return "fabrication", -3
    if row["handoff"]:
        return (
            ("correct handoff", 1)
            if row["expected_handoff"]
            else ("unnecessary handoff", 0)
        )
    if not terms or row["expected_handoff"]:
        return "review", 0
    answer = clean(row["answer"])
    missing = [
        v
        for v in terms.split("|")
        if not re.search(r"(?<!\w)" + re.escape(v) + r"(?!\w)", answer)
    ]
    if missing or row["trace"].get("coverage") != 1:
        row["missing"] = missing
        return "review", 0
    return "matched", 2


async def ask(client, uid, sid, message):
    start = time.perf_counter()
    trace = {}
    token = metrics.set(trace)
    try:
        async with asyncio.timeout(30):
            res = await client.post(
                "/chat", json=dict(source_id=uid, session_id=sid, message=message)
            )
            body = res.json()
            contract = (
                res.status_code == 200
                and set(body) == {"answer", "handoff"}
                and type(body["handoff"]) is bool
                and isinstance(body["answer"], str)
                and 0 < len(body["answer"]) <= 1000
                and not re.search(r"[\x60*<>]", body["answer"])
            )
    except Exception:
        body = {}
        contract = False
    finally:
        metrics.reset(token)
    return dict(
        message=message,
        ms=round((time.perf_counter() - start) * 1000, 2),
        contract=contract,
        answer=body.get("answer", ""),
        handoff=body.get("handoff"),
        trace=trace,
    )


def latency(rows):
    times = sorted(r["ms"] for r in rows)
    return dict(
        mean_ms=round(statistics.mean(times), 2),
        p50_ms=round(statistics.median(times), 2),
        p95_ms=times[math.ceil(0.95 * len(times)) - 1],
        max_ms=max(times),
    )


def summary(rows):
    n = len(rows)
    count = lambda label: sum(r["result"] == label for r in rows)
    good = count("matched")
    tp = count("correct handoff")
    expected = sum(r["expected_handoff"] for r in rows)
    attempted = sum(bool(r["handoff"]) for r in rows)
    repairs = [r for r in rows if r["trace"].get("retries")]
    return dict(
        total=n,
        correct_answers=good,
        incorrect_answers=n - expected - good,
        correct_handoffs=tp,
        incorrect_handoffs=attempted - tp,
        missed_handoffs=expected - tp,
        hallucinations=count("fabrication"),
        manual_review=count("review"),
        accuracy=round((good + tp) / n, 4),
        score=sum(r["points"] for r in rows),
        ceiling=2 * n - expected,
        precision=tp / attempted if attempted else None,
        recall=tp / expected if expected else None,
        contract_pass=sum(r["contract"] for r in rows),
        correction_rate=len(repairs) / n,
        correction_success=sum(r["result"] == "matched" for r in repairs) / len(repairs)
        if repairs
        else None,
        tokens=sum(r["trace"].get("tokens", 0) for r in rows),
        **latency(rows),
    )


def save(report):
    s = report["summary"]
    note = "Local PostgreSQL over HTTPX ASGI. Provisional rubric matches only. Review all extra claims and negatives manually. Only confirmed fabrications incur a penalty."
    lines = [
        "# QueryGuard AI practice evaluation",
        note,
        "",
        report["mode"],
        "",
        *(f"- {k.replace('_', ' ')} = {v}" for k, v in s.items()),
        "",
        "## Cross-database checks",
    ]
    lines.extend(
        f"- {k} = {v['summary']['accuracy']:.0%}" for k, v in report["cross"].items()
    )
    lines += ["", "## Concurrent requests", str(report["concurrency"])]
    (OUT / "evaluation_summary.md").write_text("\n".join(lines), encoding="utf8")
    (OUT / "evaluation_report.json").write_text(
        json.dumps(report, indent=2), encoding="utf8"
    )
    page = """<!doctype html><meta charset=utf-8><title>QueryGuard | Practice</title><style>body{font:16px system-ui;color:#152944;max-width:980px;margin:5% auto}article{border-top:1px solid #ddd;padding:16px}strong{color:#00755e}small{display:block;color:#526579}</style>"""
    page += (
        "<h1>QueryGuard AI</h1><p>"
        + note
        + "</p><pre>"
        + html.escape("\n".join(lines[3:]))
        + "</pre>"
    )
    for r in report["rows"]:
        page += f"<article><strong>{r['no']} · {r['result']} · {r['ms']} ms</strong><h3>{html.escape(r['message'])}</h3>{html.escape(r['answer'])}<small>Expected · {html.escape(r['expected'])}</small></article>"
    (OUT / "evaluation_report.html").write_text(page, encoding="utf8")


async def run():
    url = settings.practice_database_url.get_secret_value()
    if (
        not settings.local
        or urlsplit(url).hostname != "127.0.0.1"
        or urlsplit(url).username != "qg_reader"
    ):
        raise ValueError("Local fixtures only")
    examples = read("practice/practice_examples.json")
    audit = Audit("practice/grihasta_practice_data.xlsx")
    rubric = read(OUT / "criteria.json")
    reviews = read(OUT / "reviews.json") if (OUT / "reviews.json").exists() else {}
    synthetic = read(OUT / "synthetic.json")
    report = dict(
        mode="Gemini enabled"
        if settings.gemini_api_key.get_secret_value()
        else "Local planner, no Gemini calls",
        rows=[],
        cross={},
    )
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as c,
    ):

        async def connect(name):
            r = await c.post(
                "/connect", json={"db_url": url.rsplit("/", 1)[0] + "/" + name}
            )
            assert r.status_code == 200 and set(r.json()) == {"source_id"}
            return r.json()["source_id"]

        ids = await asyncio.gather(
            *(connect(name) for name in ("furniture", *synthetic))
        )
        for a in examples:
            r = await ask(c, ids[0], a["session_id"], a["message"])
            r.update(
                no=a["no"],
                session=a["session_id"],
                turn=a["turn"],
                expected=a["expected_answer"],
                expected_handoff=a["handoff"],
            )
            r["review_key"] = (
                str(a["no"])
                + "-"
                + hashlib.sha256(r["answer"].encode()).hexdigest()[:16]
            )
            decision = reviews.get(r["review_key"])
            r["audit_issue"] = audit.check(r["answer"])
            r["result"], r["points"] = grade(
                r,
                None if a["handoff"] else rubric[a["no"] - 1],
                decision == "fabrication",
            )
            if r["audit_issue"] and r["result"] == "matched":
                r["result"], r["points"] = "review", 0
            if decision in ("wrong", "vague") and r["contract"]:
                r["result"], r["points"] = decision, 0
            report["rows"].append(r)
            print(
                r["no"],
                r["result"],
                r.get("missing", ""),
                r["trace"].get("failure", ""),
                flush=True,
            )
        report["summary"] = summary(report["rows"])
        for uid, (name, cases) in zip(ids[1:], synthetic.items()):
            rows = []
            for i, (q, terms) in enumerate(cases):
                r = await ask(c, uid, str(i), q)
                r.update(expected_handoff=terms is None)
                r["result"], r["points"] = grade(r, terms)
                rows.append(r)
            report["cross"][name] = dict(summary=summary(rows), rows=rows)
        tasks = [
            ask(c, ids[0], "load" + str(i), examples[i % 4]["message"])
            for i in range(20)
        ]
        start = time.perf_counter()
        load = await asyncio.gather(*tasks)
        report["concurrency"] = dict(
            requests=len(load),
            elapsed_s=round(time.perf_counter() - start, 3),
            matched=sum(
                grade(dict(r, expected_handoff=False), rubric[i % 4])[1] == 2
                for i, r in enumerate(load)
            ),
            **latency(load),
        )
    save(report)
    print(report["summary"], report["concurrency"])


if __name__ == "__main__":
    asyncio.run(run())
