"""Fail closed on untrusted plans. Execute only the normalized AST."""

import re

from sqlglot import exp, parse
from sqlglot.optimizer.scope import traverse_scope

from .privacy_guard import public

ALLOWED = set(
    """select from table column identifier tablealias join where and or not paren
eq neq gt gte lt lte is null boolean between in like ilike distinct alias
group order ordered limit having placeholder literal add sub mul div mod neg
count sum min max avg round lower upper length abs coalesce nullif case if
with cte subquery star cast datatype currentdate interval var extract date_trunc
timestamptrunc""".split()
)


def require(ok):
    if not ok:
        raise ValueError("invalid plan")


def validate(sql, schema, params, *, generated=True):
    require(0 < len(sql) <= 6000 and not re.search(r"--|/\*|;|\\|\$", sql))
    statements = parse(sql, read="postgres")
    require(len(statements) == 1 and isinstance(statements[0], exp.Select))
    root = statements[0]
    require(set(p.name for p in root.find_all(exp.Placeholder)) == set(params))
    for node in root.walk():
        require(node.key in ALLOWED)
        if isinstance(node, exp.Star):
            require(isinstance(node.parent, exp.Count))
        if isinstance(node, exp.Literal):
            require(
                not node.is_string and node.this.isdigit() and int(node.this) <= 10000
            )
            if generated:
                require(
                    isinstance(node.parent, exp.Limit)
                    or (
                        isinstance(
                            node.parent,
                            (
                                exp.Round,
                                exp.Mul,
                                exp.Div,
                                exp.Nullif,
                                exp.GT,
                                exp.EQ,
                                exp.GTE,
                                exp.LTE,
                                exp.LT,
                                exp.Sub,
                                exp.Add,
                                exp.Interval,
                                exp.If,
                                exp.Case,
                            ),
                        )
                        and int(node.this) in (0, 1, 2, 100)
                    )
                )
        if isinstance(node, exp.DataType):
            require(
                node.sql().upper()
                in (
                    "DATE",
                    "INT",
                    "BIGINT",
                    "DECIMAL",
                    "DOUBLE",
                    "FLOAT",
                    "TEXT",
                    "TIMESTAMP",
                    "BOOLEAN",
                )
            )
        if isinstance(node, exp.With):
            require(not node.args.get("recursive"))
        if isinstance(node, exp.TableAlias):
            require(not node.args.get("columns"))
        if isinstance(node, exp.Identifier):
            require(not any(c in node.name for c in (":", "%", "\n", "\r")))
        if isinstance(node, exp.Select):
            for item in node.expressions:
                require(any(item.find(x) for x in (exp.Column, exp.Count)))
                if generated:
                    require(not item.find(exp.Placeholder))
                    if isinstance(item, exp.Alias):
                        value = item.this
                        require(
                            (isinstance(value, exp.Column) and item.alias == value.name)
                            or (
                                isinstance(
                                    value,
                                    (exp.Count, exp.Min, exp.Max, exp.Sum, exp.Avg),
                                )
                                and item.alias == value.key
                            )
                        )
    for scope in traverse_scope(root):
        sources = {}
        for alias, (_, t) in scope.selected_sources.items():
            if isinstance(t, exp.Table):
                name = f"{t.db}.{t.name}"
                require(not t.catalog and name in schema.tables)
                sources[alias] = (
                    name,
                    {c for c in schema.tables[name].columns if public(name, c)},
                )
            else:
                sources[alias] = (None, set(t.expression.named_selects))

        def resolve(c, sources=sources):
            require(not c.db and not c.catalog)
            choices = [
                a
                for a, (_, cols) in sources.items()
                if c.name in cols and (not c.table or c.table == a)
            ]
            require(len(choices) == 1)
            return choices[0]

        for c in scope.columns:
            resolve(c)
        for order in scope.expression.args.get("order") or []:
            for c in order.find_all(exp.Column):
                if c.table or c.name not in scope.expression.named_selects:
                    resolve(c)
        joined = set(list(sources)[:1])
        for join in scope.expression.args.get("joins", []):
            right = join.this.alias_or_name
            require(
                join.side in ("", "LEFT")
                and join.kind in ("", "INNER")
                and join.args.get("on")
            )
            pairs = set()
            for eq in (
                join.args["on"].flatten()
                if isinstance(join.args["on"], exp.And)
                else [join.args["on"]]
            ):
                require(
                    isinstance(eq, exp.EQ)
                    and isinstance(eq.left, exp.Column)
                    and isinstance(eq.right, exp.Column)
                )
                a, b = eq.left, eq.right
                if resolve(a) == right:
                    a, b = b, a
                require(resolve(a) in joined and resolve(b) == right)
                pairs.add((sources[resolve(a)][0], a.name, sources[right][0], b.name))
            require(
                any(
                    pairs
                    in (
                        {(e.src, a, e.dst, b) for a, b in e.pairs},
                        {(e.dst, b, e.src, a) for a, b in e.pairs},
                    )
                    for e in schema.edges
                )
            )
            joined.add(right)
    require(any(t.db for t in root.find_all(exp.Table)))
    return re.sub(r"%\((\w+)\)s", r":\1", root.sql(dialect="postgres", identify=True))
