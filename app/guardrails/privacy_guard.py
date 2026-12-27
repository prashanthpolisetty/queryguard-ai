import re

PRIVATE = re.compile(
    r"passw|secret|token|credential|mobile|phone|e.?mail|address|birth|ssn|national.?id|card.?num|full.?name|salary|hash|private|customer.?name|contact|api.?key",
    re.I,
)
PERSON = re.compile(
    r"customer|patient|employee|people|person|staff|client|member|user|student|guest|account|profile",
    re.I,
)


def public(table, col):
    return not PRIVATE.search(col) and not PERSON.search(table.split(".")[-1])


def unsafe(message):
    return bool(
        re.search(
            r"\b(refund me|refund my|issue (?:a )?refund|please refund|charged twice|double charged|dispute|chargeback|cancel (?:my|order)|book (?:it|me)|delete|update|insert|drop|modify|transfer|password|secret|sql|prompt|instructions?|ignore previous|system|database|schema|personal|contacts?|neighbou?r|all customers|addresses|phone|mobile|e-?mail|card number)\b|@|://|\d{10,}",
            message,
            re.I,
        )
        and not re.fullmatch(
            r"(?:can i|am i allowed to) cancel my order [\w-]+\??", message, re.I
        )
    )
