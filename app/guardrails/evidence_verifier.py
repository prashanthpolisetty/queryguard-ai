"""A response is assembled from cited cells and recomputable operations."""

from datetime import date, time
from decimal import Decimal, ROUND_HALF_UP
from dataclasses import dataclass, field
import re

HANDOFF = {"answer": "A team member will help you with this request.", "handoff": True}


def display(value):
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, date):
        return value.strftime("%d %b %Y")
    if isinstance(value, time):
        return value.strftime("%I:%M %p")
    if isinstance(value, (int, Decimal)):
        return f"{value:,}"
    return " ".join(str(value).split())


def saving(price, base):
    return base - price


def percent(price, base):
    return (Decimal(base - price) * 100 / Decimal(base)).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP
    )


def total(price, n):
    return price * n


@dataclass
class Evidence:
    rows: list = field(default_factory=list)
    claims: list = field(default_factory=list)

    def add(self, rows):
        self.rows.extend(rows)
        return rows

    def cell(self, row, key):
        value = row[key]
        if value is None:
            raise ValueError
        self.claims.append(
            (value, lambda: row[key] if any(r is row for r in self.rows) else None)
        )
        return display(value)

    def calc(self, fn, *args):
        value = fn(*args)
        self.claims.append((value, lambda: fn(*args)))
        return display(value)

    def verify(self, answer, trace):
        checked = [display(v) for v, replay in self.claims if v == replay()]
        trace["claims"] = len(self.claims)
        trace["coverage"] = len(checked) / len(self.claims) if self.claims else 0
        if not answer or not self.rows or trace["coverage"] != 1 or len(answer) > 1000:
            return HANDOFF
        if re.search(
            r"[\x00-\x1f\x60*<>]|://|@|\b(select|insert|sql|password|prompt|ignore previous|secret)\b",
            answer,
            re.I,
        ):
            return HANDOFF
        numbers = lambda x: set(re.findall(r"\d+(?:\.\d+)?", x.replace(",", "")))
        if numbers(answer) - numbers(" ".join(checked)):
            return HANDOFF
        return {"answer": answer, "handoff": False}
