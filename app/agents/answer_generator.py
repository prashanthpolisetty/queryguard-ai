"""Deterministic plans for common lookup, commerce and policy questions."""

import re

from app.guardrails.evidence_verifier import percent, saving, total
from app.intelligence.entity_resolver import resolve
from app.intelligence.policy_reasoner import SEARCH, apply, policy
from app.intelligence.query_normalizer import quantity

from .query_planner import Map, Query, words


def describe(r, e, quantity=1):
    parts = []
    for k in ("label", "size", "shade", "material", "place", "city"):
        if r.get(k):
            parts.append(e.cell(r, k))
    for k, title in [
        ("stage", "status"),
        ("received", "delivered"),
        ("promised", "promised delivery"),
        ("date", "starts"),
        ("opens", "opens"),
        ("closes", "closes"),
        ("closed", "weekly closure"),
        ("warranty", "warranty in months"),
        ("units", "quantity"),
        ("paid", "unit price"),
        ("amount", "total"),
    ]:
        if r.get(k) is not None:
            parts.append(title + " " + e.cell(r, k))
    if "count" in r:
        n = e.cell(r, "count")
        if isinstance(r["count"], bool):
            parts.append("available " + n)
        else:
            parts.append(
                "out of stock (0 available)" if not r["count"] else n + " available"
            )
    if "price" in r:
        price = r["price"]
        parts.append("price " + e.cell(r, "price"))
        if quantity != 1:
            parts.append(
                "× " + e.calc(int, quantity) + " = " + e.calc(total, price, quantity)
            )
        base = r.get("base")
        if base and base > price:
            parts.append(
                e.calc(saving, price, base)
                + " off "
                + e.cell(r, "base")
                + " ("
                + e.calc(percent, price, base)
                + "%)"
            )
        elif base == price:
            parts.append("no discount")
    return ", ".join(parts)


def constrain(q, filters):
    for key, terms in filters.items():
        for term in q.m.corrections.get(key, terms):
            q.filter(key, term if key == "code" else "%" + term + "%", "ILIKE")


async def transaction(reader, m, ref, kind, e, s):
    if not m.tx or "reference" not in m.refs or "_" in ref:
        return
    q = Query(m, m.tx)
    _, c = m.refs["reference"]
    typ = m.schema.tables[m.tx].columns[c]["type"]
    q.filter(
        "reference", int(ref) if "int" in typ else ref, "=" if "int" in typ else "ILIKE"
    )
    fields = "reference stage promised received place amount"
    if kind == "warranty" and (
        "warranty" not in m.refs or "month" not in m.refs["warranty"][1].lower()
    ):
        return
    if kind in ("contents", "warranty", "returns"):
        if "paid" not in m.refs:
            return
        fields = "reference label size shade paid units received"
        if kind == "warranty":
            fields += " warranty"
        if kind == "returns" and "kind" in m.refs:
            fields += " kind"
    rows = e.add(await q.run(reader, fields, distinct=False))
    if not rows:
        return
    if len(rows) > 1 and kind in ("returns", "warranty"):
        rows = [r for r in rows if any(w in s.split() for w in words(r["label"]))]
        if len(rows) != 1:
            return
    answer = (
        next(
            (
                w.rstrip("s").capitalize() + " "
                for w in words(m.tx.split(".")[-1])
                if w.rstrip("s") in ("booking", "invoice", "reservation")
            ),
            "Order ",
        )
        + e.cell(rows[0], "reference").replace(",", "")
        + ". "
        + ". ".join(describe(r, e) for r in rows)
    )
    if kind in SEARCH:
        rule = await policy(reader, m, kind, e)
        answer += ". " + apply(kind, rule, rows[0], e)
    return answer, {"ref": ref}


async def local(reader, s, kind, prior, e, tables):
    m = Map(reader.schema, tables)
    ref = re.search(
        r"\b(?:order|reservation|booking|invoice)\s*(?:number|id|no\.?)?\s*#?([a-z-]*\d[\w-]*)",
        s,
    )
    if ref and re.search(
        r"\b(refund|discount|exchange|address|email|phone|customer|owner)\b", s
    ):
        return
    if ref or (prior.get("ref") and re.search(r"\b(it|my order|that order)\b", s)):
        return await transaction(reader, m, ref[1] if ref else prior["ref"], kind, e, s)
    if (
        m.rules
        and "topic" in m.refs
        and re.search(r"\b(policy|rules?|terms|guidelines?)\b", s)
        and kind == "lookup"
    ):
        terms = [
            w
            for w in words(s)
            if w
            not in "what is the your a policy rule rules terms guidelines for on".split()
        ]
        if len(terms) == 1:
            q = Query(m, m.rules)
            q.filter("topic", "%" + terms[0] + "%", "ILIKE")
            rows = e.add(await q.run(reader, "body"))
            if len(rows) == 1:
                return e.cell(rows[0], "body"), {}
    if (
        kind in ("shipping", "payment", "warranty")
        and m.rules
        and re.search(r"\b(policy|rules|terms)\b", s)
    ):
        return await policy(reader, m, kind, e), {}
    if kind in ("cancel", "returns") and m.rules and "order" not in s:
        return await policy(reader, m, kind, e), {}
    if kind == "order" or re.search(
        r"\b(custom|launch|dispute|refund|delivery time)\b", s
    ):
        return
    if m.place and kind == "location":
        attrs = reader.schema.tables[m.place].columns
        for c, meta in attrs.items():
            terms = [w for w in words(c) if w not in ("has", "is", "with")]
            if (
                meta["type"] == "boolean"
                and terms
                and all(w in words(s) for w in terms)
            ):
                m.refs["flag"] = (m.place, c)
                q = Query(m, m.place)
                q.filter("flag", True)
                rows = e.add(await q.run(reader, "place city flag"))
                if rows:
                    return ". ".join(describe(r, e) for r in rows), {}
    filters, follow = await resolve(reader, m, s, prior, kind)
    if follow is None:
        return
    if follow and kind == "lookup":
        kind = prior.get("kind", kind)
    memo = {"terms": filters, "kind": kind, "fuzzy": bool(m.corrections)}
    if kind in ("hours", "location") and m.place:
        if not filters and kind == "location" and "which" not in s:
            return
        q = Query(m, m.place)
        constrain(q, filters)
        if kind == "hours" and "opens" not in m.refs:
            return
        rows = e.add(
            await q.run(
                reader,
                "place city opens closes closed" if kind == "hours" else "place city",
            )
        )
        if rows:
            return ". ".join(describe(r, e) for r in rows), memo
        return
    if not m.item or not (filters or "cheap" in s or "expensive" in s):
        return
    if not set(filters).intersection(
        ("kind", "label", "code", "material", "size", "shade")
    ) and not re.search(r"cheap|expensive", s):
        return
    if "label" in filters and "status" in m.refs:
        q = Query(m, m.item)
        constrain(q, {k: v for k, v in filters.items() if k in ("label", "kind")})
        match = e.add(await q.run(reader, "label status"))
        if len(match) != 1:
            return
        r = match[0]
        if str(r["status"]).lower() in ("discontinued", "inactive", "retired"):
            return e.cell(r, "label") + " is " + e.cell(r, "status") + ".", memo
    needs_stock = kind == "availability" or ("available" in s and kind not in SEARCH)
    if needs_stock and not m.inventory:
        return
    if kind == "warranty" and (
        "warranty" not in m.refs or "month" not in m.refs["warranty"][1].lower()
    ):
        return
    keys = "label size shade material price base date"
    if kind == "warranty":
        keys = "label warranty"
    if needs_stock:
        keys += " count place city"
    if needs_stock and "other" in s:
        keys = "label size count place"
    q = Query(m, m.priced or m.item)
    # Enumerate the full set for a single dimension before giving a negative.
    scope = {
        k: v
        for k, v in filters.items()
        if k != "shade" and not (kind == "shipping" and k in ("place", "city"))
    }
    constrain(q, scope)
    if "saleable" in m.refs:
        q.filter("saleable", True)
    if "status" in m.refs:
        status = q.ref("status")
        q.where.append(
            "("
            + " OR ".join(
                f"{status} ILIKE {q.bind(x)}"
                for x in ("active", "available", "live", "open", "published")
            )
            + ")"
        )
    limit = re.search(
        r"(under|below|above|over|less than|more than)\s*(?:rs\.? ?|₹)?(\d+)", s
    )
    if limit:
        q.filter(
            "price",
            int(limit[2]),
            "<" if limit[1] in ("under", "below", "less than") else ">",
        )
    sort = (
        '"price" ' + ("DESC" if "expensive" in s else "ASC")
        if "price" in m.refs and "price" in keys
        else None
    )
    single = bool(re.search("cheap|lowest|expensive", s))
    if single and needs_stock:
        t, c = m.refs["count"]
        if m.schema.tables[t].columns[c]["type"] == "boolean":
            q.filter("count", True)
        else:
            q.filter("count", 0, ">")
    if single and "shade" in filters:
        constrain(q, {"shade": filters["shade"]})
    rows = e.add(await q.run(reader, keys, sort, 1 if single else None))
    if not rows:
        return
    if kind == "price" and "price" not in rows[0]:
        return
    prefix = ""
    if "shade" in filters and not single:
        selected = [
            r
            for r in rows
            if all(w in str(r.get("shade")).lower() for w in filters["shade"])
        ]
        if selected:
            rows = selected
        elif any(not r.get("shade") for r in rows):
            return
        else:
            prefix = "No match in the requested colour. Other options include "
    if needs_stock:
        if any(r["count"] is None for r in rows):
            return
        if (
            len(rows) == 1
            and rows[0]["count"] == 0
            and "place" in filters
            and rows[0].get("city")
        ):
            alt = Query(m, m.priced)
            constrain(alt, {k: v for k, v in filters.items() if k != "place"})
            alt.filter("city", rows[0]["city"])
            alt.filter("count", 0, ">")
            if "saleable" in m.refs:
                alt.filter("saleable", True)
            rows = rows + e.add(await alt.run(reader, keys))
        elif len(rows) > 1 and not any(r["count"] for r in rows):
            prefix = "Out of stock. "
    qty = quantity(s)
    answer = prefix + ". ".join(describe(r, e, qty) for r in rows)
    if kind in ("shipping", "payment"):
        if len(rows) != 1 or prefix:
            return
        answer += ". " + apply(kind, await policy(reader, m, kind, e), rows[0], e)
    if kind == "warranty" and m.rules and filters.get("kind"):
        trial = await policy(reader, m, "returns", e, optional=True)
        if trial and any(w in trial.lower() for w in filters["kind"]):
            answer += ". " + trial
    return answer, memo
