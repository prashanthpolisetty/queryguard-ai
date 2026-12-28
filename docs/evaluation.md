# Reproducing the practice run

Load the fixtures and run the following from the repository root.

```powershell
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m scripts.run_evaluation
```

Unit tests use controlled data. Integration tests require the local PostgreSQL environment. They exercise real queries and include deliberately simulated model failures and plan repair. Leave the key blank for an offline planner run. A configured key enables real fallback calls and can incur usage. The report records measured tokens when returned. A configured provider may receive zero calls if local plans suffice.

The evaluator sends JSON over HTTPX ASGI to the actual FastAPI routes, preserving every session and turn. Its clock includes routing, workflow and database execution. Public proxy, network and TLS latency are excluded. P95 uses nearest rank. Twenty concurrent requests use distinct sessions and four different lookups.

## Scoring

| Outcome | Points |
|---|---:|
| Correct answer | 2 |
| Correct handoff | 1 |
| Wrong, vague, unnecessary escalation, invalid or late response | 0 |
| Confirmed fabricated fact | -3 |

The 30-turn ceiling is 55. Short required facts in `evaluation/criteria.json` are annotations of the official examples. The evaluator normalizes punctuation and checks entity, date and numeric terms as well as API compliance. An independent workbook audit checks recognized price, stock, transaction amount and discount phrases. Any mismatch or missing evidence requires review. Examples such as an unsolicited alternative, a reversed comparison or a false qualifier can fool automated checks.

Read `evaluation/evaluation_report.html` side by side with expected answers. For a confirmed error, map the corresponding JSON `review_key` to `"fabrication"`, `"wrong"` or `"vague"` in an ignored `evaluation/reviews.json` object and rerun. The key incorporates the turn and answer digest. A changed answer requires a new review. A zero fabrication count means none were confirmed.

`evaluation/evaluation_report.json` includes individual traces, cross-database checks and concurrency. `evaluation/evaluation_summary.md` summarizes the latest run. Corrections are counted by turns that needed a retry. Success is undefined if none needed one. Independent lodging and academy expectations come from their seed SQL. These small fixtures demonstrate some adaptation and cannot predict hidden-database accuracy.

All reports are practice-only and excluded from Git. Never run this harness on scoring sources.

## Measured local run on 28 December 2026

Python 3.11, one FastAPI worker and the PostgreSQL 17 Compose fixture. No Gemini key was set. All 39 pytest cases passed. Provider repair and outage scenarios used mocks.

| Check | Observed |
|---|---|
| Practice rubric | 25 matched answers, 5 correct handoffs, 55/55 provisional |
| Contract checks | 30 of 30 |
| Confirmed fabrications | 0 |
| Handoff precision and recall | 100% each |
| Practice mean / median / P95 / max | 203.68 / 220.30 / 420.68 / 477.63 ms |
| Concurrent ASGI | 20 of 20 matched, 2.876 s wall time |
| Lodging / academy | 5 of 5 / 7 of 7 |
| Separate Uvicorn loopback replay | 30 identical responses, 205.65 ms mean and 456.72 ms maximum |
| Parallel loopback replay | 20 identical responses, 2700.60 ms mean and 2971.92 ms maximum |
| Registration over loopback | 156.05 ms for furniture |

The local planner required no SQL repair in this run. These timings are snapshots, not hosted service guarantees. No organizer or live model score is available.
