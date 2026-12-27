"""Calls to the AI models, plus an offline stand-in so the project runs without a key.

Chat uses the OpenAI-compatible format, so CHAT_BASE_URL and CHAT_MODEL can point at another
provider. Embeddings use Gemini's own endpoint.
"""

import base64
import hashlib
import logging
import math
import time

import httpx

from .config import EMBED_DIM, settings
from .text import normalise

log = logging.getLogger(__name__)
client = httpx.Client(timeout=90)


class AIError(RuntimeError):
    """A message that is safe to show to the person using the app."""


def post(url: str, body: dict, headers: dict) -> dict:
    """POST with retries. Free plans hit rate limits often, so 429 is expected."""
    delay = 4.0
    for attempt in range(5):
        try:
            response = client.post(url, json=body, headers=headers)
        except httpx.TransportError as exc:
            if attempt == 4:
                raise AIError("Could not reach the AI service. Check the connection.") from exc
            time.sleep(delay)
            delay *= 2
            continue
        if response.status_code == 200:
            return response.json()
        log.warning("AI service returned %s: %s", response.status_code, response.text[:500])
        if response.status_code not in (429, 500, 502, 503, 504) or attempt == 4:
            break
        retry_after = response.headers.get("retry-after", "")
        time.sleep(min(float(retry_after) if retry_after.isdigit() else delay, 60))
        delay *= 2

    if response.status_code == 429:
        raise AIError("The free AI quota is used up for now. Try again later.")
    if response.status_code in (400, 401, 403, 404):
        raise AIError("The AI service rejected the request. Check the API key and model names.")
    raise AIError("The AI service is not responding. Try again in a minute.")


# --- Embeddings ---------------------------------------------------------------------------------


def embed_model_id() -> str:
    return "offline-trigrams" if settings.offline else f"{settings.embed_model}:{EMBED_DIM}"


def embed_documents(title: str, texts: list[str]) -> list[list[float]]:
    if settings.offline:
        return [offline_vector(t) for t in texts]
    prompts = [f"title: {title} | text: {t}" for t in texts]
    vectors: list[list[float]] = []
    for start in range(0, len(prompts), 20):
        vectors += gemini_embed(prompts[start : start + 20])
    return vectors


def embed_query(question: str) -> list[float]:
    if settings.offline:
        return offline_vector(question)
    return gemini_embed([f"task: search result | query: {question}"])[0]


def gemini_embed(texts: list[str]) -> list[list[float]]:
    model = f"models/{settings.embed_model}"
    body = {
        "requests": [
            {
                "model": model,
                "content": {"parts": [{"text": t}]},
                "output_dimensionality": EMBED_DIM,
            }
            for t in texts
        ]
    }
    data = post(
        f"{settings.embed_base_url}/{model}:batchEmbedContents",
        body,
        {"x-goog-api-key": settings.gemini_api_key},
    )
    vectors = [e["values"] for e in data.get("embeddings", [])]
    if len(vectors) != len(texts) or any(len(v) != EMBED_DIM for v in vectors):
        raise AIError(f"The embedding model did not return one {EMBED_DIM}-number vector per text.")
    return vectors


def offline_vector(text: str) -> list[float]:
    """Hash 3-letter pieces into a vector. It matches spelling, not meaning."""
    vector = [0.0] * EMBED_DIM
    padded = f"  {normalise(text)}  "
    for i in range(len(padded) - 2):
        digest = hashlib.blake2b(padded[i : i + 3].encode(), digest_size=4).digest()
        vector[int.from_bytes(digest) % EMBED_DIM] += 1.0
    length = math.sqrt(sum(v * v for v in vector)) or 1.0
    return [v / length for v in vector]


# --- Chat and page reading ----------------------------------------------------------------------


def chat(messages: list[dict]) -> str:
    data = post(
        f"{settings.chat_base_url}/chat/completions",
        {"model": settings.chat_model, "messages": messages, "reasoning_effort": "low"},
        {"Authorization": f"Bearer {settings.gemini_api_key}"},
    )
    content = data["choices"][0]["message"].get("content")
    if not content:
        raise AIError("The AI service returned an empty reply. Try again.")
    return content.strip()


TRANSCRIBE = """Transcribe all the text on this page exactly as printed, in reading order.
Keep Urdu in Urdu script and English in English. Copy every number digit for digit.
Separate paragraphs with a blank line. Write each table row on its own line.
If part of the page is unreadable, write [unreadable] there. Never guess or summarise.
Return only the text. If the page has no text, return [blank]."""


def transcribe(png: bytes) -> str:
    image = "data:image/png;base64," + base64.b64encode(png).decode()
    text = chat(
        [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": TRANSCRIBE},
                    {"type": "image_url", "image_url": {"url": image}},
                ],
            }
        ]
    )
    return "" if text == "[blank]" else text
