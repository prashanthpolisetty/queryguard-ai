# QueryGuard AI

A customer support API for the Ekam AI Build Sprint. Connect a read-only PostgreSQL database at `POST /connect`, then ask questions at `POST /chat`. Check liveness at `GET /health`.

Each source gets an isolated pool and a graph of tables, columns and keys. The service checks inferred references against live data. LangGraph routes common lookups through local parameterized SQL plans. For unfamiliar questions, optional Gemini Flash receives a masked request and filtered schema metadata. Rows and credentials stay local.

SQLGlot checks the query structure before read-only execution. The answer builder cites live cells and uses deterministic calculations. A guard checks evidence and answer length. Sessions remember customer filters and re-query current facts. Missing evidence or a request requiring human action triggers a handoff.

## Run locally

Use Python 3.11+, Docker Compose and the five organizer files extracted into `practice/`.

```powershell
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m scripts.configure
docker compose up -d --wait pg
.venv\Scripts\python -m scripts.load_practice_data
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m scripts.run_evaluation
.venv\Scripts\python -m uvicorn app.main:app --port 8000
```

For model planning set `GEMINI_API_KEY` and `GEMINI_MODEL` in the ignored `.env`. Set `ENABLE_DEMO_DASHBOARD=true` locally for the [dashboard](http://127.0.0.1:8000/demo/).

Practice results are provisional. Ambiguous vocabulary and complex policies can produce errors or handoffs.

See [architecture](docs/architecture.md), [API](docs/api_reference.md), [setup](docs/database_setup.md), [evaluation](docs/evaluation.md), [security](docs/security.md), [deployment](docs/deployment.md), [design](docs/design_decisions.md), [demo](docs/demo_script.md) and [interview notes](docs/interview_preparation.md).
