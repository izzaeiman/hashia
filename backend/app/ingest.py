"""Add documents: read the pages, split them into chunks, embed them, store them.

Command line:  python -m app.ingest ../samples
"""

import hashlib
import logging
import sys
from pathlib import Path

from . import ai
from .db import connect, init_schema
from .extract import NO_OCR, ExtractError, read_file
from .text import chunk_page, normalise

log = logging.getLogger(__name__)
TYPES = {".pdf", ".txt", ".md"}


def register(filename: str, data: bytes) -> tuple[str, bool]:
    """Save the file. Returns (id, is_new). Adding the same file twice is harmless."""
    digest = hashlib.sha256(data).hexdigest()
    title = Path(filename).stem.replace("_", " ").replace("-", " ").strip() or filename
    title = title[0].upper() + title[1:]
    model = ai.embed_model_id()
    with connect() as conn:
        conn.execute(
            "delete from documents where sha256 = %s and embed_model = %s and status = 'failed'",
            (digest, model),
        )
        row = conn.execute(
            """insert into documents (title, filename, sha256, embed_model, file)
               values (%s, %s, %s, %s, %s)
               on conflict (sha256, embed_model) do nothing returning id""",
            (title, filename, digest, model, data),
        ).fetchone()
        if row:
            return str(row["id"]), True
        row = conn.execute(
            "select id from documents where sha256 = %s and embed_model = %s", (digest, model)
        ).fetchone()
        return str(row["id"]), False


def process(document_id: str, engine: str | None = None) -> str | None:
    """Fill in a registered document. Returns an error message, or None if it worked."""
    try:
        with connect() as conn:
            doc = conn.execute(
                "select title, filename, file from documents where id = %s", (document_id,)
            ).fetchone()
        pages, reader = read_file(doc["filename"], bytes(doc["file"]), engine)
        rows = [(n, c) for n, page in enumerate(pages, 1) for c in chunk_page(page)]
        vectors = ai.embed_documents(doc["title"], [c for _, c in rows])
        with connect() as conn:
            with conn.cursor() as cur:
                cur.executemany(
                    """insert into chunks (document_id, page, content, search_text, embedding)
                       values (%s, %s, %s, %s, %s::vector)""",
                    [
                        (document_id, page, content, normalise(content), str(vector))
                        for (page, content), vector in zip(rows, vectors, strict=True)
                    ],
                )
            conn.execute(
                "update documents set status = 'ready', pages = %s, reader = %s where id = %s",
                (len(pages), reader, document_id),
            )
        return None
    except Exception as exc:
        known = isinstance(exc, (ExtractError, ai.AIError))
        if not known:
            log.exception("Could not process document %s", document_id)
        message = str(exc) if known else "Something went wrong while reading this file."
        with connect() as conn:
            conn.execute(
                "update documents set status = 'failed', error = %s where id = %s",
                (message, document_id),
            )
        return message


def main(paths: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows terminals cannot print Urdu otherwise
    init_schema()
    files: list[Path] = []
    for path in map(Path, paths):
        files += sorted(path.iterdir()) if path.is_dir() else [path]
    files = [f for f in files if f.suffix.lower() in TYPES]
    if not files:
        print("Usage: python -m app.ingest <file or folder> ...   (PDF, TXT, MD)")
        return 1
    failed = 0
    for file in files:
        document_id, is_new = register(file.name, file.read_bytes())
        if not is_new:
            print(f"already added  {file.name}")
            continue
        print(f"reading        {file.name} ...", flush=True)
        error = process(document_id)
        failed += bool(error)
        print(f"FAILED         {error}" if error else "done")
        with connect() as conn:
            row = conn.execute(
                "select reader from documents where id = %s", (document_id,)
            ).fetchone()
        if NO_OCR in (row["reader"] or ""):
            print("WARNING        No OCR for the Urdu pages, so their text is probably scrambled.")
            print("               Add GEMINI_API_KEY to .env, then run this again.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
