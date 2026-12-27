"""Find the passages most likely to answer a question.

Meaning search (vectors) works across languages and wording. Keyword search is better at exact
things like "Rs. 1,500" or "form B". Hybrid runs both and merges the two rankings.
"""

from dataclasses import dataclass
from typing import Literal

from . import ai
from .db import connect
from .text import keywords

Mode = Literal["hybrid", "vector", "keyword"]
CANDIDATES = 20
RRF_K = 60  # the usual constant for reciprocal rank fusion


@dataclass
class Passage:
    id: int
    document_id: str
    title: str
    filename: str
    page: int
    content: str
    score: float = 0.0


COLUMNS = "c.id, d.id::text as document_id, d.title, d.filename, c.page, c.content"
READY = "d.status = 'ready' and d.embed_model = %(model)s"


def vector_search(conn, question: str) -> list[Passage]:
    rows = conn.execute(
        f"""select {COLUMNS} from chunks c join documents d on d.id = c.document_id
            where {READY} order by c.embedding <=> %(vector)s::vector, c.id limit %(limit)s""",
        {
            "model": ai.embed_model_id(),
            "vector": str(ai.embed_query(question)),
            "limit": CANDIDATES,
        },
    )
    return [Passage(**r) for r in rows]


def keyword_search(conn, question: str) -> list[Passage]:
    words = keywords(question)
    if not words:
        return []
    # Any word may match (OR). Real questions rarely repeat every word of the answer.
    query = " | ".join(f"'{w}'" for w in words)
    rows = conn.execute(
        f"""select {COLUMNS} from chunks c join documents d on d.id = c.document_id,
                 to_tsquery('english', %(query)s) q
            where {READY} and c.tsv @@ q
            order by ts_rank_cd(c.tsv, q, 1) desc, c.id limit %(limit)s""",
        {"model": ai.embed_model_id(), "query": query, "limit": CANDIDATES},
    )
    return [Passage(**r) for r in rows]


def fuse(rankings: list[list[Passage]]) -> list[Passage]:
    """Reciprocal rank fusion: being near the top of either list counts, both counts more."""
    merged: dict[int, Passage] = {}
    for ranking in rankings:
        for rank, passage in enumerate(ranking, 1):
            kept = merged.setdefault(passage.id, passage)
            kept.score += 1 / (RRF_K + rank)
    return sorted(merged.values(), key=lambda p: (-p.score, p.id))


def search(
    question: str,
    mode: Mode = "hybrid",
    keyword_texts: list[str] | None = None,
    limit: int = 6,
) -> list[Passage]:
    """keyword_texts are other forms of the question, such as its translation."""
    with connect() as conn:
        rankings = []
        if mode in ("hybrid", "vector"):
            rankings.append(vector_search(conn, question))
        if mode in ("hybrid", "keyword"):
            rankings += [keyword_search(conn, text) for text in keyword_texts or [question]]
    return fuse(rankings)[:limit]
