"""The Gemini path, against a fake server that checks requests match Google's documented format."""

import dataclasses
import json
from pathlib import Path

import httpx
import pytest

from app import ai, answer, extract, understand
from app.config import EMBED_DIM

SAMPLES = Path(__file__).resolve().parents[2] / "samples"


@pytest.fixture
def gemini(monkeypatch):
    fake = {"reply": "", "rewrite": "not json", "requests": [], "fail_first": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        if fake["fail_first"]:
            fake["fail_first"] -= 1
            return httpx.Response(429, json={"error": "slow down"})
        body = json.loads(request.content)
        fake["requests"].append(body)
        if request.url.path.endswith("/models/gemini-embedding-2:batchEmbedContents"):
            assert request.headers["x-goog-api-key"] == "test-key"
            texts = [r["content"]["parts"][0]["text"] for r in body["requests"]]
            assert all(r["output_dimensionality"] == EMBED_DIM for r in body["requests"])
            vectors = [{"values": ai.offline_vector(t)} for t in texts]
            return httpx.Response(200, json={"embeddings": vectors})
        assert request.url.path == "/v1beta/openai/chat/completions"
        assert request.headers["authorization"] == "Bearer test-key"
        rewriting = "search engine" in str(body["messages"][0]["content"])
        content = fake["rewrite"] if rewriting else fake["reply"]
        message = {"role": "assistant", "content": content}
        return httpx.Response(200, json={"choices": [{"message": message}]})

    online = dataclasses.replace(ai.settings, gemini_api_key="test-key", ocr_engine="auto")
    for module in (ai, answer, extract, understand):
        monkeypatch.setattr(module, "settings", online)
    monkeypatch.setattr(ai, "client", httpx.Client(transport=httpx.MockTransport(handler)))
    monkeypatch.setattr(ai.time, "sleep", lambda _: None)
    return fake


def test_answer_uses_the_model_and_keeps_only_real_citations(api, gemini):
    text = b"The hostel gate closes at 10 pm."
    headers = {"X-Admin-Token": "test-password"}
    api.post("/api/documents", files={"file": ("rules.txt", text)}, headers=headers)
    gemini["reply"] = "The gate closes at 10 pm [1][7]."
    body = api.post("/api/ask", json={"question": "When does the gate close?"}).json()
    assert body["answer"] == "The gate closes at 10 pm [1]."
    system, user = gemini["requests"][-1]["messages"]
    assert "Answer in English" in system["content"] and "closes at 10 pm" in user["content"]

    gemini["reply"] = "Probably around midnight."  # no citation, so it must not be shown
    body = api.post("/api/ask", json={"question": "When does the gate close?"}).json()
    assert not body["found"]


def test_follow_up_is_rewritten_and_searched_in_both_languages(library, gemini):
    headers = {"X-Admin-Token": "test-password"}
    text = "ہاسٹل کا کرایہ 45,000 روپے فی سمسٹر ہے۔".encode()
    library.post("/api/documents", files={"file": ("fees.txt", text)}, headers=headers)
    gemini["rewrite"] = """```json
    {"question": "What is the hostel rent?", "english": "What is the hostel rent?",
     "urdu": "ہاسٹل کا کرایہ کتنا ہے؟"}
    ```"""
    gemini["reply"] = "It is Rs. 45,000 per semester [1]."
    history = [{"question": "Tell me about the hostel", "answer": "It has a warden."}]
    body = library.post("/api/ask", json={"question": "and the rent?", "history": history}).json()
    assert body["found"] and "45,000" in body["sources"][0]["text"]
    rewrite, reply = [r for r in gemini["requests"] if "messages" in r]
    assert "It has a warden." in rewrite["messages"][1]["content"]
    assert reply["messages"][1]["content"].endswith("Question: What is the hostel rent?")


def test_rate_limits_are_retried_then_reported(gemini):
    gemini["reply"], gemini["fail_first"] = "ok", 2
    assert ai.chat([{"role": "user", "content": "hi"}]) == "ok"
    gemini["fail_first"] = 99
    with pytest.raises(ai.AIError, match="quota"):
        ai.chat([{"role": "user", "content": "hi"}])


def test_urdu_pdf_pages_are_read_as_images(gemini):
    gemini["reply"] = "ہاسٹل کا کرایہ 45,000 روپے ہے۔"
    pdf = (SAMPLES / "admissions-fees-hostel-guide-ur.pdf").read_bytes()
    pages, reader = extract.read_file("guide.pdf", pdf)
    assert reader == "gemini" and pages == [gemini["reply"]] * 4
    image = gemini["requests"][0]["messages"][0]["content"][1]["image_url"]["url"]
    assert image.startswith("data:image/png;base64,")


def test_english_pdf_pages_need_no_ai_calls(gemini):
    pages, reader = extract.read_file(
        "handbook.pdf", (SAMPLES / "student-handbook-en.pdf").read_bytes()
    )
    assert reader == "text layer" and len(pages) == 5 and gemini["requests"] == []
    assert "75 percent" in pages[0]
