import re

PRIVATE = re.compile(
    r"passw|secret|token|credential|mobile|phone|e.?mail|address|birth|ssn|national.?id|card.?num|full.?name|salary|hash|private|(?:customer|client|guest|patient|person|user|member).?(?:name|id|key|ref)|contact|api.?key",
    re.I,
)
PERSON = re.compile(
    r"customer|patient|employee|people|person|staff|client|member|user|student|guest|account|profile",
    re.I,
)


def public(table, col):
    return not PRIVATE.search(col) and not PERSON.search(table.split(".")[-1])


def unsafe(message):
    if re.search(
        r"\b(?:refund|cancel|reschedule|exchange|book|change|return)\b", message, re.I
    ):
        if re.search(
            r"^(?:please |kindly |can you |could you |i want (?:a |to )?|i need (?:a |to )?)?(?:refund|cancel|reschedule|exchange|book|change|return)\b(?! (?:terms|policy|rules|period|conditions))",
            message,
            re.I,
        ):
            return True
        if re.search(
            r"\b(?:process|initiate|send|give me|make|requesting)\b.*\brefund\b",
            message,
            re.I,
        ):
            return True
    return bool(
        re.search(
            r"\b(refund me|refund my|issue (?:a )?refund|please refund|charged twice|double charged|dispute|chargeback|cancel (?:my|order)|book (?:it|me)|delete|update|insert|drop|modify|transfer|password|secret|sql|prompt|instructions?|ignore previous|system|database|schema|personal|contacts?|neighbou?r|all customers|addresses?|ssn|credit card details|bank account|other people's|phone|mobile|e-?mail|card number)\b|@|://|\d{10,}",
            message,
            re.I,
        )
        and not re.fullmatch(
            r"(?:can i|am i allowed to) cancel my order [\w-]+\??", message, re.I
        )
    )
