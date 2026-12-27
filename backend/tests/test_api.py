from app import main

ADMIN = {"X-Admin-Token": "test-password"}


def ask(api, question):
    return api.post("/api/ask", json={"question": question})


def test_answers_come_with_a_source(library):
    body = ask(library, "How much is the rechecking fee?").json()
    assert body["found"] and "1,500" in body["answer"]
    source = body["sources"][0]
    assert source["title"] == "Handbook" and source["page"] == 1
    assert library.get(source["url"]).status_code == 200


def test_urdu_question_gets_an_urdu_answer(library):
    body = ask(library, "ہاسٹل کا کرایہ کتنا ہے؟").json()
    assert body["found"] and body["language"] == "ur" and "45,000" in body["answer"]


def test_unknown_question_is_refused(library):
    body = ask(library, "Who won the cricket world cup?").json()
    assert not body["found"] and body["sources"] == []


def test_question_with_search_symbols_is_safe(library):
    assert ask(library, "fee' | !& :* (books) \\ <->").status_code == 200


def test_uploads_need_the_password(api):
    file = {"file": ("a.txt", b"hello")}
    assert api.post("/api/documents", files=file).status_code == 401
    wrong_type = {"file": ("a.exe", b"hello")}
    assert api.post("/api/documents", files=wrong_type, headers=ADMIN).status_code == 415


def test_same_file_is_added_once(library):
    file = {"file": ("copy.txt", library.get(first_file(library)).content)}
    assert library.post("/api/documents", files=file, headers=ADMIN).json()["is_new"] is False
    assert len(library.get("/api/documents").json()) == 2


def first_file(api) -> str:
    return f"/api/documents/{api.get('/api/documents').json()[0]['id']}/file"


def test_broken_pdf_reports_a_clear_error(api):
    api.post("/api/documents", files={"file": ("bad.pdf", b"not a pdf")}, headers=ADMIN)
    document = api.get("/api/documents").json()[0]
    assert document["status"] == "failed" and "damaged" in document["error"]


def test_deleting_a_document_removes_its_answers(library):
    for document in library.get("/api/documents").json():
        url = f"/api/documents/{document['id']}"
        assert library.delete(url).status_code == 401
        assert library.delete(url, headers=ADMIN).status_code == 204
    assert not ask(library, "How much is the rechecking fee?").json()["found"]


def test_daily_limit(library, monkeypatch):
    monkeypatch.setitem(main.today, "count", 10_000)
    assert ask(library, "How much is the rechecking fee?").status_code == 429
