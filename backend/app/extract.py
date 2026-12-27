"""Turn a file into a list of page texts.

Urdu needs special care. PDFs store Urdu as positioned letter shapes, and every text extractor
tested on the sample guide returned broken words and numbers in the wrong place. So a page that
is in Urdu, or has no text at all (a scan), is turned into a picture and read with OCR.
"""

import io
import shutil
import subprocess
from pathlib import Path

import pypdfium2 as pdfium

from . import ai
from .config import settings
from .text import urdu_share

NO_OCR = "text layer (no OCR)"  # Urdu read this way is usually scrambled


class ExtractError(ValueError):
    """A message that is safe to show to the person uploading."""


def tesseract_reads_urdu() -> bool:
    if not shutil.which("tesseract"):
        return False
    result = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True)
    return "urd" in result.stdout.split()


def pick_engine() -> str:
    if settings.ocr_engine != "auto":
        return settings.ocr_engine
    if not settings.offline:
        return "gemini"
    return "tesseract" if tesseract_reads_urdu() else "text"


def tesseract(png: bytes) -> str:
    result = subprocess.run(
        ["tesseract", "-", "-", "-l", "urd+eng"], input=png, capture_output=True, timeout=120
    )
    if result.returncode:
        raise ExtractError("Tesseract could not read a page. Is its Urdu language pack installed?")
    return result.stdout.decode("utf-8")


def read_pdf(data: bytes, engine: str) -> tuple[list[str], str]:
    try:
        pdf = pdfium.PdfDocument(data)
    except pdfium.PdfiumError as exc:
        raise ExtractError("This PDF is damaged or password protected.") from exc

    with pdf:
        if len(pdf) > settings.max_pages:
            raise ExtractError(f"This PDF has over {settings.max_pages} pages. Split it first.")
        pages, readers = [], set()
        engine_missing = engine == "text" and settings.ocr_engine == "auto"
        for page in pdf:
            text = page.get_textpage().get_text_range()
            needs_ocr = len(text.strip()) < 20 or urdu_share(text) > 0.2
            if needs_ocr and engine != "text":
                buffer = io.BytesIO()
                page.render(scale=200 / 72, grayscale=True).to_pil().save(buffer, "PNG")
                read = ai.transcribe if engine == "gemini" else tesseract
                text = read(buffer.getvalue())
                readers.add(engine)
            else:
                readers.add(NO_OCR if needs_ocr and engine_missing else "text layer")
            pages.append(text)
    return pages, " + ".join(sorted(readers))


def read_file(filename: str, data: bytes, engine: str | None = None) -> tuple[list[str], str]:
    """Return (text of each page, how it was read)."""
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf":
        pages, reader = read_pdf(data, engine or pick_engine())
    elif suffix in (".txt", ".md"):
        try:
            pages, reader = [data.decode("utf-8-sig")], "text file"
        except UnicodeDecodeError as exc:
            raise ExtractError("Save this text file as UTF-8, then add it again.") from exc
    else:
        raise ExtractError("Only PDF, TXT and MD files are supported.")

    if not any(p.strip() for p in pages):
        raise ExtractError("No text was found. A scanned PDF needs OCR: set GEMINI_API_KEY.")
    return pages, reader
