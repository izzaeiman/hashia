"""Prepare a question for searching.

One short AI call does two jobs:
1. A follow-up like "and for hostel students?" is rewritten so it makes sense by itself.
2. The question is translated, so keyword search can match pages in both languages.
"""

import json
import logging
import re
from dataclasses import dataclass, field

from . import ai
from .config import settings

log = logging.getLogger(__name__)

PROMPT = """You prepare questions for a search engine over Urdu and English documents.

Return only JSON with these keys:
"question": the new question in its own language, rewritten so it makes sense without the
conversation. If it already does, copy it unchanged.
"english": that question in English.
"urdu": that question in Urdu script.

Do not answer the question. Do not add details that nobody mentioned."""


@dataclass
class Turn:
    question: str
    answer: str


@dataclass
class Query:
    question: str
    keyword_texts: list[str] = field(default_factory=list)


def understand(question: str, history: list[Turn] | None = None) -> Query:
    plain = Query(question, [question])
    if settings.offline:
        return plain

    turns = "\n".join(f"User: {t.question}\nAssistant: {t.answer}" for t in history or [])
    reply = ai.chat(
        [
            {"role": "system", "content": PROMPT},
            {
                "role": "user",
                "content": f"Conversation so far:\n{turns or '(none)'}\n\nNew question: {question}",
            },
        ]
    )
    try:
        data = json.loads(re.search(r"\{.*\}", reply, re.DOTALL).group())
        texts = [str(data[key]).strip() for key in ("question", "english", "urdu")]
    except (AttributeError, KeyError, TypeError, ValueError):
        log.warning("Could not read the rewritten question, so the original is used: %.200s", reply)
        return plain
    if not texts[0]:
        return plain
    return Query(texts[0], list(dict.fromkeys(t for t in texts if t)))
