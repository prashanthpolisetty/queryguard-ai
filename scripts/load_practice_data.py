"""Only administer the isolated Compose cluster created by scripts.configure."""

import asyncio
import datetime as dt
import re
from pathlib import Path
from urllib.parse import urlsplit

import asyncpg
import pandas as pd
from dotenv import dotenv_values

COUNTS = dict(
    stores=8,
    products=54,
    variants=226,
    stock=1808,
    customers=700,
    orders=1800,
    order_items=3024,
    policies=6,
)
PACK = Path("practice")
FIXTURES = ("furniture", "lodging", "academy")


def workbook():
    book = pd.ExcelFile(PACK / "grihasta_practice_data.xlsx", engine="openpyxl")
    for table, count in COUNTS.items():
        frame = pd.read_excel(
            book, sheet_name=table, dtype=object, keep_default_na=False
        )
        if len(frame) != count:
            raise ValueError(f"Unexpected sheet size for {table}")

        def convert(key, x):
            if x == "" or pd.isna(x):
                return None
            if key.endswith("_at"):
                return dt.time.fromisoformat(str(x))
            if isinstance(x, dt.datetime):
                return x.date()
            return x

        yield (
            table,
            [
                tuple(convert(k, x) for k, x in zip(frame.columns, row))
                for row in frame.itertuples(index=False, name=None)
            ],
        )


async def main():
    env = dotenv_values()
    user = urlsplit(env["PRACTICE_DATABASE_URL"])
    if (
        user.hostname != "127.0.0.1"
        or user.username != "qg_reader"
        or not re.fullmatch("[a-f0-9]{40}", user.password or "")
    ):
        raise SystemExit("Use scripts.configure with a dedicated local Compose cluster")
    opts = dict(
        host=user.hostname,
        port=user.port,
        user="qg_owner",
        password=env["LOCAL_ADMIN_PASSWORD"],
        ssl=False,
    )
    admin = await asyncpg.connect(database="postgres", **opts)
    try:
        if not await admin.fetchval("SELECT 1 FROM pg_roles WHERE rolname='qg_reader'"):
            await admin.execute(
                f"CREATE ROLE qg_reader LOGIN PASSWORD '{user.password}'"
            )
        await admin.execute("ALTER ROLE qg_reader SET default_transaction_read_only=on")
        for db in FIXTURES:
            if not await admin.fetchval(
                "SELECT 1 FROM pg_database WHERE datname=$1", db
            ):
                await admin.execute(f"CREATE DATABASE {db}")
    finally:
        await admin.close()
    for db in FIXTURES:
        conn = await asyncpg.connect(database=db, **opts)
        try:
            async with conn.transaction():
                if db == "furniture":
                    sql = (PACK / "practice_schema.sql").read_text()
                    await conn.execute(
                        sql.replace("CREATE TABLE ", "CREATE TABLE IF NOT EXISTS ")
                    )
                    for table, rows in workbook():
                        params = ",".join(f"${i + 1}" for i in range(len(rows[0])))
                        await conn.executemany(
                            f"INSERT INTO {table} VALUES ({params}) ON CONFLICT DO NOTHING",
                            rows,
                        )
                        n = await conn.fetchval(f"SELECT count(*) FROM {table}")
                        if n != COUNTS[table]:
                            raise ValueError(table)
                        print(table, n)
                    print("Total", sum(COUNTS.values()))
                else:
                    await conn.execute(Path(f"evaluation/{db}.sql").read_text())
                await conn.execute(
                    "GRANT USAGE ON SCHEMA public TO qg_reader; GRANT SELECT ON ALL TABLES IN SCHEMA public TO qg_reader"
                )
        finally:
            await conn.close()
        reader = await asyncpg.connect(
            env["PRACTICE_DATABASE_URL"].rsplit("/", 1)[0] + "/" + db, ssl=False
        )
        try:
            assert await reader.fetchval("SHOW transaction_read_only") == "on"
            print(db, "reader OK")
        finally:
            await reader.close()


if __name__ == "__main__":
    asyncio.run(main())
