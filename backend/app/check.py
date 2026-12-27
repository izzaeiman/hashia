"""Check the setup before the first run:  python -m app.check"""

import sys

from . import ai
from .config import settings
from .db import connect, init_schema
from .extract import pick_engine


def step(name: str, action) -> bool:
    try:
        print(f"ok      {name}: {action()}")
        return True
    except Exception as exc:
        print(f"FAILED  {name}: {exc}")
        return False


def database() -> str:
    init_schema()
    with connect() as conn:
        row = conn.execute("select extversion from pg_extension where extname = 'vector'")
        return f"connected, pgvector {row.fetchone()['extversion']}"


def main() -> int:
    results = [step("database", database)]
    if settings.offline:
        print("note    no GEMINI_API_KEY, so the app will run in offline mode")
    else:
        results.append(step("embeddings", lambda: f"{len(ai.embed_query('سلام'))} numbers"))
        ask = [{"role": "user", "content": "Reply with the single word: ready"}]
        results.append(step(f"chat ({settings.chat_model})", lambda: ai.chat(ask)))
    results.append(step("Urdu page reader", pick_engine))
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
