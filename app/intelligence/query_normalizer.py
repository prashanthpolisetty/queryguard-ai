import re
from decimal import Decimal

from rapidfuzz.fuzz import ratio
from rapidfuzz.process import extractOne

VOCAB = "warranty mattress available discount delivery cancellation return refund price quantity stock".split()


def normalize(message):
    s = message.lower().replace("’", "'")
    s = re.sub(r"(?<=\d),(?=\d)", "", s)
    s = re.sub(
        r"(?<![\w-])(\d+(?:\.\d+)?)\s*(k|lakhs?)\b",
        lambda m: str(int(Decimal(m[1]) * (1000 if m[2] == "k" else 100000))),
        s,
    )
    s = re.sub(r"\bkitna stock hai\b", "available quantity", s)
    s = re.sub(r"\b(?:kitne ka|kitna hai|kitne mein)\b", "price", s)
    s = re.sub(r"\b(?:sasta|sasti|sabse sasta)\b", "cheapest", s)
    s = re.sub(r"\b(?:qty|availability)\b", "available", s)
    s = re.sub(r"\b(?:daam|keemat|kimat|costs?)\b", "price", s)

    def fix(m):
        hit = extractOne(m[0], VOCAB, scorer=ratio, score_cutoff=86)
        return hit[0] if hit else m[0]

    s = re.sub(r"(?<![\w-])[a-z]{6,}(?![\w-])", fix, s)
    return " ".join(s.split())


def quantity(s):
    m = re.search(
        r"\b(?:for|need|buy|want)\s+(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\b(?!\s*(?:seat|door|cm|ft|inch|kg|mm))",
        s,
    )
    if not m:
        return 1
    return (
        int(m[1])
        if m[1].isdigit()
        else "zero one two three four five six seven eight nine ten".split().index(m[1])
    )


def topic(s):
    for kind, pattern in [
        ("cancel", r"cancel"),
        ("returns", r"\breturns?\b"),
        ("warranty", "warranty"),
        ("payment", r"\bemi\b|instal+ment"),
        ("shipping", r"delivery (?:charges?|fee|price)|shipping fee"),
        ("contents", "what did|items in|contents"),
        ("order", r"\border\b"),
        (
            "availability",
            "stock|available|availability|vacan|seats|other stores|rooms? left",
        ),
        ("hours", r"\b(open|clos|timing|hours)"),
        (
            "price",
            "cheap|expensive|discount|price|how much|under|below|tuition|rate|fee",
        ),
        ("location", r"\b(store|branch|location|outlet)s?\b"),
    ]:
        if re.search(pattern, s):
            return kind
    return "lookup"
