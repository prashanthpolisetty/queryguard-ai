"""Generate local secrets without printing or replacing existing settings."""

import os
from pathlib import Path
from secrets import token_hex

path = Path(".env")
if not path.exists():
    path.write_text(Path(".env.example").read_text())
settings = dict(
    line.split("=", 1) for line in path.read_text().splitlines() if "=" in line
)
if settings.get("PRACTICE_DATABASE_URL") and "LOCAL_ADMIN_PASSWORD" not in settings:
    raise SystemExit(
        "Existing database settings detected. Use a separate checkout for local fixtures."
    )
if not settings.get("PRACTICE_DATABASE_URL"):
    port = os.getenv("LOCAL_PG_PORT", "55439")
    reader = token_hex(20)
    url = f"postgresql://qg_reader:{reader}@127.0.0.1:{port}/furniture"
    data = path.read_text().replace(
        "PRACTICE_DATABASE_URL=", "PRACTICE_DATABASE_URL=" + url, 1
    )
    path.write_text(
        data + f"\nLOCAL_ADMIN_PASSWORD={token_hex(24)}\nLOCAL_PG_PORT={port}\n"
    )
print("Local settings ready")
