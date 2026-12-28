# HTTP API

Send JSON directly to the HTTPS root with no auth. The local default is `http://127.0.0.1:8000`.

## POST /connect

Percent-encode username and password components. Provide a read-only role.

```json
{"db_url":"postgresql://reader@db.example.org:5432/catalog?sslmode=verify-full"}
```

Status 200 returns exactly one field.

```json
{"source_id":"opaque-source-id"}
```

Malformed input returns 422. Refused destinations, inaccessible catalogs and exhausted capacity return a generic 400. The default connection deadline is 50 seconds.

## POST /chat

```json
{"source_id":"opaque-source-id","session_id":"s01","message":"What is the cheapest available item?"}
```

Valid requests return status 200, a plain answer up to 1,000 characters and a JSON boolean. Verified answers use false. Unknown sources, unsupported requests and insufficient evidence can yield the following.

```json
{"answer":"A team member will help you with this request.","handoff":true}
```

Send turns in order. Use a fresh session ID to reset. IDs allow 200 characters each. Messages allow 2,000. The default 25-second deadline includes lock acquisition. A true flag signals that the caller should route to support. No support ticket is created.

## GET /health

Returns `{"status":"ok"}` without querying any business database.

## Smoke test

Run this Python from the project root while the local server is running.

```python
from dotenv import dotenv_values
import httpx
with httpx.Client(base_url="http://127.0.0.1:8000", timeout=60) as client:
    uri = dotenv_values()["PRACTICE_DATABASE_URL"]
    source = client.post("/connect", json={"db_url":uri}).raise_for_status().json()["source_id"]
    for message in ("Where is my order 51790?", "What did I order in it?"):
        turn = dict(source_id=source, session_id="demo", message=message)
        print(client.post("/chat", json=turn).json())
```
