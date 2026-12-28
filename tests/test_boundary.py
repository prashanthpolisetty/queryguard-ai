import pytest

from app.config import settings
from app.database.connection_manager import options
from app.database.schema_discovery import Edge, Schema, Table
from app.guardrails.sql_validator import validate

schema = Schema(
    {
        "public.a": Table({"id": {}, "price": {}, "email": {}}),
        "public.b": Table({"aid": {}, "v": {}}),
    },
    [Edge("public.b", "public.a", (("aid", "id"),))],
)


@pytest.mark.parametrize(
    "sql",
    [
        "DROP TABLE public.a",
        "DELETE FROM public.a",
        "UPDATE public.a SET id=1",
        "TRUNCATE public.a",
        "INSERT INTO public.a DEFAULT VALUES",
        "CREATE TABLE public.x AS SELECT id FROM public.a",
        "ALTER TABLE public.a RENAME TO x",
        "COPY public.a TO STDOUT",
        "SELECT id FROM public.a; SELECT id FROM public.a",
        "WITH x AS (DELETE FROM public.a RETURNING id) SELECT id FROM x",
        "SELECT oid FROM pg_catalog.pg_class",
        "SELECT pg_sleep(1) FROM public.a",
        "SELECT id INTO test FROM public.a",
        "SELECT * FROM public.a",
        "SELECT bad FROM public.a",
        "SELECT email FROM public.a",
        "SELECT a.id FROM public.a a JOIN public.b b ON b.v=a.id",
        "SELECT id FROM (SELECT email AS id FROM public.a) x",
        "SELECT id FROM public.a FOR UPDATE",
    ],
)
def test_deny(sql):
    with pytest.raises(Exception):
        validate(sql, schema, {})


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT id FROM public.a WHERE price > :val",
        "WITH x AS (SELECT id FROM public.a) SELECT id FROM x",
        "SELECT a.id, SUM(b.v) FROM public.a a LEFT JOIN public.b b ON b.aid=a.id GROUP BY a.id HAVING COUNT(*)>0 ORDER BY a.id LIMIT 4",
        "SELECT MIN(price),MAX(price),AVG(price),COUNT(DISTINCT id) FROM public.a",
        "SELECT CASE WHEN price>0 THEN price ELSE 0 END FROM public.a",
    ],
)
def test_allow(sql):
    checked = validate(sql, schema, {"val": 3} if ":val" in sql else {})
    assert "SELECT" in checked and "%(" not in checked


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "host",
    [
        "127.0.0.1",
        "[::1]",
        "169.254.169.254",
        "192.168.0.2",
        "10.2.3.4",
        "[fc00::1]",
        "localhost",
    ],
)
async def test_destinations(host, monkeypatch):
    monkeypatch.setattr(settings, "app_env", "production")
    with pytest.raises(ValueError):
        await options("postgresql://test@" + host + "/db")
