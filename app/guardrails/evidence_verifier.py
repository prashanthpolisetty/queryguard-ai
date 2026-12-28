"""A response is assembled from cited cells and recomputable operations."""

import re
from dataclasses import dataclass, field
from datetime import date, time
from decimal import ROUND_HALF_UP, Decimal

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
    labels: set = field(default_factory=set)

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

    def label(self, key):
        text = key.replace("_", " ")
        self.labels.add(text)
        return text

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
        # Only a fixed template vocabulary and cited evidence may reach the customer.
        grammar = """order reservation booking invoice status delivered promised delivery starts opens closes weekly closure warranty in months days years quantity unit price total available out of stock no discount off match the requested colour other options include is yes cancellation free before shipping standard return window closed on within outside stated period based qualifies does not city limits"""
        words = lambda text: set(re.findall(r"[^\W\d_]+", text.casefold()))
        if words(answer) - words(" ".join([grammar, *checked, *self.labels])):
            return HANDOFF
        if re.search(r"\b\d{10,}\b", answer):
            return HANDOFF
        if numbers(answer) - numbers(" ".join(checked)):
            return HANDOFF
        return {"answer": answer, "handoff": False}
