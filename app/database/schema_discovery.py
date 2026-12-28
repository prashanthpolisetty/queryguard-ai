import re
from collections import deque
from dataclasses import dataclass, field

from rapidfuzz.fuzz import ratio
from sqlalchemy import text

COLUMNS = """
SELECT c.table_schema AS ns,c.table_name AS tbl,c.column_name AS col,c.data_type AS typ,
c.is_nullable='YES' AS nullable, pg_catalog.col_description(t.oid,a.attnum) AS note,
pg_catalog.obj_description(t.oid,'pg_class') AS description
FROM information_schema.columns c
JOIN pg_catalog.pg_namespace n ON n.nspname=c.table_schema
JOIN pg_catalog.pg_class t ON t.relnamespace=n.oid AND t.relname=c.table_name
JOIN pg_catalog.pg_attribute a ON a.attrelid=t.oid AND a.attname=c.column_name
WHERE c.table_schema NOT IN ('pg_catalog','information_schema') AND c.table_schema !~ '^pg_'
AND t.relkind IN ('r','p') AND pg_catalog.has_table_privilege(t.oid,'SELECT')
ORDER BY 1,2,c.ordinal_position LIMIT 10001
"""
KEYS = """
SELECT n.nspname||'.'||t.relname AS src, k.contype::text AS kind,
m.nspname||'.'||r.relname AS dst,
ARRAY(SELECT attname::text FROM unnest(k.conkey) WITH ORDINALITY u(i,o)
JOIN pg_attribute ON attrelid=t.oid AND attnum=i ORDER BY o) AS cols,
ARRAY(SELECT attname::text FROM unnest(k.confkey) WITH ORDINALITY u(i,o)
JOIN pg_attribute ON attrelid=r.oid AND attnum=i ORDER BY o) AS refs
FROM pg_constraint k JOIN pg_class t ON k.conrelid=t.oid
JOIN pg_namespace n ON n.oid=t.relnamespace LEFT JOIN pg_class r ON r.oid=k.confrelid
LEFT JOIN pg_namespace m ON m.oid=r.relnamespace
WHERE k.contype IN ('f','p','u') AND n.nspname !~ '^pg_' AND k.convalidated
"""


def quote(name):
    return '"' + name.replace('"', '""') + '"'


def relation(name):
    return ".".join(map(quote, name.split(".")))


@dataclass
class Table:
    columns: dict = field(default_factory=dict)
    description: str | None = None
    primary: list = field(default_factory=list)
    unique: list = field(default_factory=list)


@dataclass(frozen=True)
class Edge:
    src: str
    dst: str
    pairs: tuple
    inferred: bool = False


@dataclass
class Schema:
    tables: dict[str, Table] = field(default_factory=dict)
    edges: list[Edge] = field(default_factory=list)

    def path(self, start, end):
        queue = deque([(start, [])])
        seen = {start}
        while queue:
            here, path = queue.popleft()
            if here == end:
                return path
            for edge in self.edges:
                if here not in (edge.src, edge.dst):
                    continue
                other = edge.dst if here == edge.src else edge.src
                if other not in seen:
                    seen.add(other)
                    queue.append((other, path + [edge]))
        return None

    def select(self, message, limit=16):
        tokens = set(re.findall(r"[a-z]+", message.lower()))

        def rank(t):
            words = re.findall(
                "[a-z]+", (t + " " + " ".join(self.tables[t].columns)).lower()
            )
            return sum(any(ratio(word, w) > 80 for w in tokens) for word in set(words))

        top = sorted(self.tables, key=rank, reverse=True)[:limit]
        result = set(top)
        for name in top[1:]:
            for e in self.path(top[0], name) or []:
                result.update([e.src, e.dst])
        return sorted(result)


async def discover(conn):
    schema = Schema()
    rows = (await conn.execute(text(COLUMNS))).mappings().all()
    if not rows or len(rows) > 10000:
        raise ValueError("catalog size")
    for r in rows:
        if "." in r.ns or "." in r.tbl:
            continue
        t = schema.tables.setdefault(
            f"{r.ns}.{r.tbl}", Table(description=r.description)
        )
        t.columns[r.col] = dict(type=r.typ, nullable=r.nullable, note=r.note)
    for r in (await conn.execute(text(KEYS))).mappings():
        if r.src not in schema.tables:
            continue
        t = schema.tables[r.src]
        if r.kind == "p":
            t.primary = r.cols
        if r.kind in ("p", "u"):
            t.unique.append(r.cols)
        if r.kind == "f" and r.dst in schema.tables:
            schema.edges.append(Edge(r.src, r.dst, tuple(zip(r.cols, r.refs))))
    await verify_candidates(schema, conn)
    return schema


async def verify_candidates(schema, conn):
    """Only accept unique-target candidates with live referential coverage."""
    keys = [
        (t, k[0]) for t, v in schema.tables.items() for k in v.unique if len(k) == 1
    ]
    checks = 0
    for name, table in schema.tables.items():
        for col, meta in table.columns.items():
            if col in table.primary or any(
                e.src == name and col in dict(e.pairs) for e in schema.edges
            ):
                continue
            if not re.search(r"(id|code|key|ref|no)$", col, re.I):
                continue
            candidates = []
            for dest, key in keys:
                if (
                    name == dest
                    or meta["type"] != schema.tables[dest].columns[key]["type"]
                ):
                    continue
                norm = lambda x: re.sub(r"[^a-z0-9]", "", x.lower())
                target = dest.split(".")[1].rstrip("s")
                if (
                    len(norm(col)) > 3
                    and max(ratio(norm(col), norm(s)) for s in (key, target + key))
                    >= 90
                ):
                    candidates.append((dest, key))
            if len(candidates) != 1:
                continue
            if checks >= 8:
                return
            checks += 1
            dest, key = candidates[0]
            sql = f"""SELECT bool_and(b.{quote(key)} IS NOT NULL) FROM {relation(name)} a
             LEFT JOIN {relation(dest)} b ON a.{quote(col)}=b.{quote(key)}
             WHERE a.{quote(col)} IS NOT NULL"""
            if (await conn.exec_driver_sql(sql)).scalar():
                schema.edges.append(Edge(name, dest, ((col, key),), True))
