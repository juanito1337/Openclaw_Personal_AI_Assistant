"""Shared, bounded source selection. A search plan never authorizes writes."""

import re
import unicodedata
from typing import Any

CONTRACT: dict[str, Any] = {
    "topic": r"\b(?:flug\w*|flueg\w*|flüg\w*|flights?|vuelos?|reise\w*|travel|buchung\w*|booking\w*)\b",
    "explanation": (
        r"^(?:was (?:ist|sind|bedeutet)|wie (?:kann (?:ich|man)|funktioniert)|"
        r"what (?:is|are|does)|how (?:do|does|can)|explain|erklär|erklaer)\b"
    ),
    "request": r"\b(?:such\w*|schau\w*|find\w*|search\w*|busca\w*|prüf\w*|pruef\w*)\b",
    "sources": {
        "mail": r"\b(?:e-?mails?|mails?|postfach|nachrichten|correos?)\b",
        "calendar": r"\b(?:kalender\w*|calendars?|calendario\w*)\b",
        "nextcloud": r"\b(?:nextcloud|dateien|datei|files?|documents?|dokumente\w*)\b",
    },
    "negative_prefix": (
        r"\b(?:nicht|ohne|not|without|exclude|excluding|sin)"
        r"(?:\s+(?:in|im|den|denn|dem|die|der|das|the|my|meinen|meinem|meine)){0,3}\s*$"
    ),
    "only_prefix": (
        r"\b(?:nur|ausschließlich|ausschliesslich|only|solo)"
        r"(?:\s+(?:in|im|den|dem|die|der|das|the|my|meinen|meinem|meine)){0,3}\s*$"
    ),
    "only_suffix": r"^\s+only\b",
    "source_join": r"^\s*(?:(?:,|und|oder|and|or|y|o)\s*(?:in|im|den|dem|the)?\s*)+$",
    "clarification": "Wonach soll ich suchen? Bitte nenne Reiseziel, Flugnummer oder einen Suchbegriff.",
}


def source_search_plan(prompt: str, *, write_intent: bool = False) -> dict | None:
    if write_intent:
        return None
    text = unicodedata.normalize("NFKC", prompt).casefold()
    if re.search(CONTRACT["explanation"], text):
        return None
    positive, excluded, exclusive = set(), set(), set()
    mentions = sorted(
        (match.start(), match.end(), source)
        for source, pattern in CONTRACT["sources"].items()
        for match in re.finditer(pattern, text)
    )
    previous_end, polarity = 0, "positive"
    for start, end, source in mentions:
        prefix, suffix = text[max(0, start - 80) : start], text[end:]
        if re.search(CONTRACT["negative_prefix"], prefix):
            polarity = "negative"
        elif re.search(CONTRACT["only_prefix"], prefix) or re.search(CONTRACT["only_suffix"], suffix):
            polarity = "exclusive"
        elif not previous_end or not re.fullmatch(CONTRACT["source_join"], text[previous_end:start]):
            polarity = "positive"
        if polarity == "negative":
            excluded.add(source)
        else:
            positive.add(source)
            if polarity == "exclusive":
                exclusive.add(source)
        previous_end = end
    if not (
        re.search(CONTRACT["topic"], text)
        or (re.search(CONTRACT["request"], text) and len(positive | excluded) >= 2)
    ):
        return None
    selected = (exclusive or positive or set(CONTRACT["sources"])) - excluded
    return {
        "sources": [s for s in CONTRACT["sources"] if s in selected],
        "excluded_sources": [s for s in CONTRACT["sources"] if s in excluded],
        "operation": "assistant.search.sources",
        "read_only": True,
    }
