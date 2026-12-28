"""Compile conceptual fields into bound SELECTs along discovered key paths."""

import re

from app.database.schema_discovery import quote, relation
from app.guardrails.privacy_guard import public

# Semantic vocabulary, matched on individual identifier tokens.
ROLES = {
    "place": r"store|branch|outlet|hotel|inn|shop|location|warehouse|campus",
    "item": r"product|item|course|class|suite|room|service|listing|cohort|package|vehicle|dish|book",
    "transaction": r"order|booking|reservation|purchase|invoice|shipment|transaction",
    "rules": r"policy|policie|term|rule|handbook|faq|guideline",
}
FIELDS = {
    "label": "name|title|caption|label",
    "kind": "category|type|genre",
    "city": "town|city|locality",
    "shade": "color|colour|shade|finish",
    "size": "size|dimension|capacity",
    "material": "material|fabric",
    "price": "price|rate|tuition|fee|cost|fare",
    "base": "mrp|regular|list|original",
    "saleable": "sellable|saleable|purchasable|enabled|active",
    "status": "status|state",
    "count": "qty|quantity|remaining|left|available|vacant|balance|inventory|units",
    "opens": "opens|opening|open",
    "closes": "closes|closing|close",
    "closed": "off|holiday|closed",
    "warranty": "warranty|guarantee",
    "promised": "promised|estimated|expected",
    "received": "delivered|received",
    "amount": "total|amount",
    "topic": "topic|key|subject|type|title",
    "body": "text|description|content|details|body",
    "code": "sku|code",
    "date": "start|starts|begins",
    "identifier": "id|number|code|ref|no",
}


def words(name):
    return re.findall("[a-z]+", re.sub("([a-z])([A-Z])", r"\1 \2", name).lower())


def matches(s, pattern):
    return any(
        re.fullmatch(pattern, w.rstrip("s")) or re.fullmatch(pattern, w)
        for w in words(s)
    )


class Map:
    def __init__(self, schema, tables):
        self.schema = schema
        self.tables = [t for t in tables if public(t, "")]
        self.refs = {}
        self.corrections = {}

        def role(name, required):
            return next(
                (
                    t
                    for t in self.tables
                    if matches(t.split(".")[-1], ROLES[name])
                    and self.field(t, required)
                ),
                None,
            )

        self.place = role("place", "label")
        self.item = role("item", "label")
        self.rules = role("rules", "body")
        self.tx = role("transaction", "status")

        def nearest(start, kind, skip=()):
            if not start:
                return None
            candidates = [
                (len(p), t)
                for t in self.tables
                if t not in skip
                and self.field(t, kind)
                and (p := schema.path(start, t)) is not None
                and len(p) <= 2
                and not any(self.tx in (e.src, e.dst) for e in p)
            ]
            return min(candidates, default=(0, None))[1]

        self.priced = nearest(self.item, "price")
        self.inventory = nearest(
            self.priced or self.item,
            "count",
            {edge.src for edge in schema.edges if edge.dst == self.tx},
        )

        def add(t, keys):
            for key in keys.split():
                if c := self.field(t, key):
                    self.refs[key] = (t, c)

        add(self.item, "label kind material warranty status date")
        if self.item and "kind" not in self.refs:
            parents = [
                edge.dst
                for edge in schema.edges
                if edge.src == self.item
                and edge.dst != self.place
                and self.field(edge.dst, "label")
            ]
            if len(parents) == 1:
                self.refs["kind"] = (parents[0], self.field(parents[0], "label"))
        add(self.priced or self.item, "price base saleable shade size code")
        add(self.inventory, "count")
        add(self.place, "city opens closes closed")
        if self.place:
            self.refs["place"] = (self.place, self.field(self.place, "label"))
        add(self.rules, "body topic")
        add(self.tx, "promised received amount")
        if self.tx:
            self.refs["stage"] = (self.tx, self.field(self.tx, "status"))
            pk = schema.tables[self.tx].primary
            if len(pk) == 1:
                self.refs["reference"] = (self.tx, pk[0])
            path = schema.path(self.tx, self.priced) or []
            for edge in path:
                if edge.src not in (self.tx, self.priced, self.place):
                    for key, kind in [("paid", "price"), ("units", "count")]:
                        if col := self.field(edge.src, kind):
                            self.refs[key] = (edge.src, col)

    def field(self, t, kind):
        if t:
            cols = [
                c
                for c in self.schema.tables[t].columns
                if public(t, c) and matches(c, FIELDS[kind])
            ]
            if kind == "price":
                cols = [c for c in cols if not matches(c, FIELDS["base"])]
            if kind == "status":
                cols.sort(key=lambda c: "status" not in words(c))
            return next(iter(cols), None)


class Query:
    def __init__(self, mapping, start):
        self.m = mapping
        self.alias = {start: "t0"}
        self.start = start
        self.joins = []
        self.params = {}
        self.where = []

    def ref(self, key):
        t, c = self.m.refs[key]
        if t not in self.alias:
            path = self.m.schema.path(self.start, t)
            if not path:
                raise ValueError
            for edge in path:
                new = edge.dst if edge.src in self.alias else edge.src
                if new in self.alias:
                    continue
                self.alias[new] = "t" + str(len(self.alias))
                cond = " AND ".join(
                    f"{self.alias[edge.src]}.{quote(a)} = {self.alias[edge.dst]}.{quote(b)}"
                    for a, b in edge.pairs
                )
                self.joins.append(f"JOIN {relation(new)} {self.alias[new]} ON {cond}")
        return f"{self.alias[t]}.{quote(c)}"

    def bind(self, value):
        name = f"v{len(self.params)}"
        self.params[name] = value
        return ":" + name

    def filter(self, key, value, op="="):
        self.where.append(f"{self.ref(key)} {op} {self.bind(value)}")

    async def run(self, reader, keys, order=None, limit=None, distinct=True):
        cols = ", ".join(
            f"{self.ref(k)} AS {quote(k)}" for k in keys.split() if k in self.m.refs
        )
        sql = (
            "SELECT "
            + ("DISTINCT " if distinct else "")
            + cols
            + f" FROM {relation(self.start)} t0 "
            + " ".join(self.joins)
        )
        if self.where:
            sql += " WHERE " + " AND ".join(self.where)
        if order:
            sql += " ORDER BY " + order
        if limit:
            sql += f" LIMIT {int(limit)}"
        return await reader.fetch(sql, self.params)
