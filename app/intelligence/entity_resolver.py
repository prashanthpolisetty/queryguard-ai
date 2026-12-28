"""Match only relevant public labels, with no persistent value index."""

import re

from rapidfuzz.fuzz import ratio

from app.agents.query_planner import Query

STOP = set(
    """a an is are in for i you do u have the to how me can what on of my which it at and this that about with from much show want need your our does there yes any options kya hai hain mein please only next other below under above than no cost price cheapest expensive discount stock available availability quantity have sale store stores open close time size warranty order delivery charges item items kitna material seats left nightly rate tuition course courses rooms room fees fee when where will start starts date per has buy""".split()
)


def stem(w):
    if w.endswith("sses"):
        return w[:-2]
    if w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def tokens(s):
    return [stem(x) for x in re.findall("[a-z0-9]+", s.lower())]


async def resolve(reader, m, s, prior, kind):
    follow = bool(
        re.search(
            r"^(and |what about|how much for|which other|also |instead)|\b(it|that one|them|there)\b",
            s,
        )
    )
    filters = dict(prior.get("terms", {})) if follow else {}
    if "subject" in filters:
        return {}, None
    if follow and prior.get("fuzzy"):
        s += " " + " ".join(filters.get("label", []))
    if "code" in m.refs:
        sku = re.search(r"\b[a-z]+[-\d][a-z0-9-]*\d\b", s)
        if sku and "-" in sku[0]:
            filters["code"] = [sku[0]]
            s = s.replace(sku[0], "")
    if "other" in s or "all locations" in s:
        filters.pop("place", None)
        filters.pop("city", None)
    words = [
        stem(w) for w in re.findall("[a-z0-9]+", s) if w not in STOP and not w.isdigit()
    ]
    if len(words) > 14:
        raise ValueError
    covered = set()
    for key in ("kind", "label", "size", "shade", "material", "place", "city", "code"):
        if key not in m.refs or not words:
            continue
        t, c = m.refs[key]
        if m.schema.tables[t].columns[c]["type"] not in (
            "text",
            "character varying",
            "character",
        ):
            continue
        q = Query(m, t)
        terms = [
            w for w in words if len(w) >= 2 and not (key == "label" and w in covered)
        ]
        if not terms:
            continue
        q.where.append(
            "("
            + " OR ".join(
                f"{q.ref(key)} ILIKE {q.bind('%' + w[: max(3, len(w) - 2)] + '%')}"
                for w in terms
            )
            + ")"
        )
        rows = await q.run(reader, key)
        choices = []
        for row in rows:
            value = row[key]
            parts = tokens(value)
            overlap = [w for w in parts if w in tokens(s)]
            if not set(overlap).intersection(terms):
                if key != "label":
                    continue
                fuzzy = [
                    (ratio(a, b), a, b)
                    for a in terms
                    for b in parts
                    if len(a) >= 5 and ratio(a, b) >= 85
                ]
                if not fuzzy:
                    continue
                score, a, b = max(fuzzy)
                choices.append((score, value, [b], [a]))
                continue
            if (
                key == "size"
                and parts[0].isdigit()
                and " ".join(parts) not in " ".join(tokens(s))
            ):
                continue
            if (
                key == "size"
                and len(overlap) != len(parts)
                and (parts[0].isdigit() or len(parts[0]) == 1)
            ):
                continue
            if key == "size" and set(overlap) <= covered:
                continue
            if key == "kind" and len(overlap) < len(parts):
                continue
            choices.append(
                (
                    100 * len(overlap) + int(len(overlap) == len(parts)),
                    value,
                    overlap,
                    overlap,
                )
            )
        if not choices:
            continue
        best = max(x[0] for x in choices)
        top = [x for x in choices if x[0] == best]
        if len(top) > 1:
            if (
                key in ("label", "place", "city")
                or len(set(tuple(x[2]) for x in top)) > 1
            ):
                raise ValueError
        _, value, match, userwords = top[0]
        if match != userwords:
            m.corrections[key] = match
        if key in ("place", "city"):
            filters.pop("city", None)
            filters.pop("place", None)
        if key == "label" and follow and filters.get("label") != userwords:
            for old in ("kind", "shade", "material", "size"):
                filters.pop(old, None)
        filters[key] = userwords
        covered.update(userwords)
    # Do not ignore unrecognised constraints or requested capabilities.
    if (
        set(words)
        - covered
        - {
            "option",
            "product",
            "sku",
            "other",
            "one",
            "two",
            "three",
            "four",
            "five",
            "six",
            "seven",
            "eight",
            "nine",
            "ten",
            "emi",
            "high",
            "lowest",
            "most",
            "per",
            "still",
            "location",
            "unit",
            "cheaper",
            "else",
            "many",
            "cost",
        }
    ):
        return {}, None
    return filters, follow
