import calendar
import re
from datetime import date, timedelta

from app.agents.query_planner import Query

SEARCH = {
    "cancel": "cancel",
    "returns": "return",
    "payment": "emi",
    "shipping": "deliver",
    "warranty": "warrant",
}


async def policy(reader, m, kind, ev, optional=False):
    if not m.rules or "topic" not in m.refs:
        raise ValueError
    q = Query(m, m.rules)
    q.filter("topic", "%" + SEARCH[kind] + "%", "ILIKE")
    rows = ev.add(await q.run(reader, "body"))
    if len(rows) != 1:
        if optional:
            return None
        raise ValueError
    return ev.cell(rows[0], "body")


def months_after(day, count):
    year, month = divmod(day.year * 12 + day.month - 1 + count, 12)
    return date(year, month + 1, min(day.day, calendar.monthrange(year, month + 1)[1]))


def apply(kind, rule, row, ev, day=None):
    day = day or date.today()
    norm = rule.lower().replace(",", "")
    if (
        kind == "cancel"
        and "until" in norm
        and "shipped" in norm
        and "free" in norm
        and row.get("stage") in ("processing", "pending", "unshipped")
    ):
        return "Yes, cancellation is free before shipping. " + rule
    if kind == "returns" and row.get("received"):
        match = re.search(r"within (\d+) days of delivery", norm)
        if match and not re.search(r"business|working|unless|except", norm):
            end = ev.calc(
                lambda d, n: d + timedelta(days=n), row["received"], int(match[1])
            )
            if day > row["received"] + timedelta(days=int(match[1])):
                return f"The standard return window closed on {end}. " + rule
    if kind == "warranty" and row.get("received") and row.get("warranty"):
        limit = months_after(row["received"], row["warranty"])
        return (
            ("Within" if row["received"] <= day <= limit else "Outside")
            + " the stated warranty period based on delivery. "
            + rule
        )
    if kind in ("payment", "shipping") and row.get("price") is not None:
        threshold = re.search(
            r"(above|over|below|under|at least|of) (?:rs\.? |inr |₹)?(\d+)( or more)?",
            norm,
        )
        if threshold:
            op, amount, inclusive = threshold.groups()
            amount = int(amount)
            price = row["price"]
            if kind == "payment" and op in ("above", "over") and "no-cost" in norm:
                return (
                    "The price qualifies. "
                    if price > amount
                    else "The price does not qualify. "
                ) + rule
            if kind == "shipping" and inclusive and "free" in norm:
                fee = re.search(r"below that pay ((?:rs\.? |inr |₹)?\d+)", norm)
                if fee and "within city" in norm:
                    cost = "free" if price >= amount else fee[1]
                    return "Within city limits, delivery is " + cost + ". " + rule
    return rule
