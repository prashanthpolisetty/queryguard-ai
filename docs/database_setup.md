# Practice setup

Extract the trusted kickoff PDF, SQL, data workbook and two example files directly under the ignored `practice/` directory. The loader executes the supplied SQL as the owner. Use only the official practice pack.

Install the dependencies from the README, then run from the project root.

```powershell
.venv\Scripts\python -m scripts.configure
docker compose up -d --wait pg
.venv\Scripts\python -m scripts.load_practice_data
```

Compose starts PostgreSQL 17 on loopback port 55439 with a dedicated named volume. Set `LOCAL_PG_PORT` before first setup to choose another port. Preserve the generated `.env` with this volume. Regenerating secrets cannot change existing database passwords.

The loader creates three databases and grants a separate login schema usage and SELECT privileges. It uses a transaction per database. Reruns skip conflicting keys and verify counts. They preserve existing rows without reconciling changed workbook values.

| Sheet | Rows |
|---|---:|
| stores | 8 |
| products | 54 |
| variants | 226 |
| stock | 1808 |
| customers | 700 |
| orders | 1800 |
| order_items | 3024 |
| policies | 6 |
| Total | 7626 |

The documentation sheet is ignored. Blank cells become NULL. Literal strings like None survive import. The lodging fixture uses UUIDs and vacancy flags. Academy uses remaining seats and deliberately omits a foreign key. Their SQL is under `evaluation/`.

Stop with `docker compose stop pg`. No public database or managed resource is needed.
