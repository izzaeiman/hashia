import hmac
import logging
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated
from urllib.parse import quote
from uuid import UUID

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ai
from .answer import answer
from .config import ROOT, settings
from .db import connect, init_schema
from .ingest import TYPES, process, register
from .search import Mode
from .understand import Turn

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_schema()
    with connect() as conn:  # a restart interrupts uploads that were still being read
        conn.execute(
            """update documents set status = 'failed', error = 'The server restarted. Add it again.'
               where status = 'processing'"""
        )
    yield


app = FastAPI(title="Hashia", lifespan=lifespan)


@app.exception_handler(ai.AIError)
def ai_error(_: Request, exc: ai.AIError) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, status_code=503)


# --- Limits, so a public demo cannot burn through the free AI quota ------------------------------

recent: dict[str, deque] = defaultdict(deque)
today = {"date": "", "count": 0}


def limit_questions(request: Request) -> None:
    now, date = time.monotonic(), datetime.now(UTC).date().isoformat()
    if today["date"] != date:
        today.update(date=date, count=0)
        recent.clear()
    if today["count"] >= settings.questions_per_day:
        raise HTTPException(429, "This demo has reached its daily limit. Come back tomorrow.")
    calls = recent[request.client.host if request.client else "unknown"]
    while calls and now - calls[0] > 60:
        calls.popleft()
    if len(calls) >= settings.questions_per_minute:
        raise HTTPException(429, "Too many questions at once. Wait a minute, then try again.")
    calls.append(now)
    today["count"] += 1


def require_admin(x_admin_token: Annotated[str, Header()] = "") -> None:
    if not settings.admin_token:
        raise HTTPException(403, "Set ADMIN_TOKEN on the server to manage documents here.")
    if not hmac.compare_digest(x_admin_token.encode(), settings.admin_token.encode()):
        raise HTTPException(401, "That admin password is not right.")


# --- API ----------------------------------------------------------------------------------------


class PastTurn(BaseModel):
    question: str = Field(max_length=500)
    answer: str = Field(max_length=3000)


class Question(BaseModel):
    question: str = Field(min_length=2, max_length=500)
    history: list[PastTurn] = Field(default=[], max_length=3)
    mode: Mode = "hybrid"


@app.get("/api/health")
def health() -> dict:
    with connect() as conn:
        conn.execute("select 1")
    return {"ok": True, "offline": settings.offline}


@app.post("/api/ask", dependencies=[Depends(limit_questions)])
def ask(body: Question) -> dict:
    started = time.perf_counter()
    history = [Turn(t.question, t.answer) for t in body.history]
    result = answer(body.question.strip(), body.mode, history)
    return {
        "answer": result.text,
        "language": result.language,
        "found": result.found,
        "sources": [
            {
                "number": n,
                "title": p.title,
                "page": p.page,
                "text": p.content,
                "url": f"/api/documents/{p.document_id}/file"
                + (f"#page={p.page}" if p.filename.lower().endswith(".pdf") else ""),
            }
            for n, p in enumerate(result.sources, 1)
        ],
        "seconds": round(time.perf_counter() - started, 2),
    }


@app.get("/api/documents")
def list_documents() -> list[dict]:
    with connect() as conn:
        return conn.execute(
            """select id::text, title, pages, status, error, reader from documents
               where embed_model = %s order by created_at""",
            (ai.embed_model_id(),),
        ).fetchall()


@app.post("/api/documents", status_code=202, dependencies=[Depends(require_admin)])
def add_document(file: UploadFile, background: BackgroundTasks) -> dict:
    name = Path(file.filename or "document").name
    if Path(name).suffix.lower() not in TYPES:
        raise HTTPException(415, "Only PDF, TXT and MD files are supported.")
    data = file.file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f"The file is over {settings.max_upload_mb} MB.")
    document_id, is_new = register(name, data)
    if is_new:
        background.add_task(process, document_id)
    return {"id": document_id, "is_new": is_new}


@app.delete("/api/documents/{document_id}", status_code=204, dependencies=[Depends(require_admin)])
def delete_document(document_id: UUID) -> None:
    with connect() as conn:
        conn.execute("delete from documents where id = %s", (document_id,))


@app.get("/api/documents/{document_id}/file")
def document_file(document_id: UUID) -> Response:
    with connect() as conn:
        row = conn.execute(
            "select filename, file from documents where id = %s", (document_id,)
        ).fetchone()
    if not row:
        raise HTTPException(404, "That document is no longer here.")
    is_pdf = row["filename"].lower().endswith(".pdf")
    return Response(
        bytes(row["file"]),
        media_type="application/pdf" if is_pdf else "text/plain; charset=utf-8",
        headers={
            "Content-Disposition": f"inline; filename*=UTF-8''{quote(row['filename'])}",
            "X-Content-Type-Options": "nosniff",
        },
    )


# The built website, when there is one (see the Dockerfile). During development Vite serves it.
if (site := ROOT / "frontend" / "dist").is_dir():
    app.mount("/", StaticFiles(directory=site, html=True))
