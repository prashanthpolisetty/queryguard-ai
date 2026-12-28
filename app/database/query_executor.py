from time import perf_counter

from sqlalchemy import text

from app.guardrails.sql_validator import validate


class TooMany(Exception):
    pass


class Reader:
    def __init__(self, source, trace):
        self.source = source
        self.schema = source.schema
        self.trace = trace

    async def fetch(self, sql, params=None, *, generated=False, cap=60):
        params = params or {}
        self.trace["generated"] = True
        self.trace["validated"] = False
        statement = validate(sql, self.schema, params, generated=generated)
        self.trace["validated"] = True
        start = perf_counter()
        try:
            async with self.source.engine.begin() as conn:
                await conn.exec_driver_sql("SET TRANSACTION READ ONLY")
                result = await conn.execute(
                    text(f"SELECT * FROM ({statement}) AS bounded LIMIT {cap + 1}"),
                    params,
                )
                rows = [dict(r) for r in result.mappings()]
            if len(rows) > cap or sum(len(str(r)) for r in rows) > 50000:
                raise TooMany
            return rows
        finally:
            self.trace["database_ms"] += round((perf_counter() - start) * 1000, 2)
