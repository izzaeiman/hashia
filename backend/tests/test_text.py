from app.text import chunk_page, keywords, language, normalise


def test_arabic_and_urdu_spellings_match():
    assert normalise("كتاب كي") == normalise("کتاب کی")


def test_numbers_match_however_they_are_written():
    assert normalise("Rs. 1,20,000") == normalise("rs. 120,000") == normalise("rs. ۱۲۰۰۰۰")
    assert normalise("GPA 3.70, or 4") == "gpa 3.70, or 4"


def test_language():
    assert language("What is the fee?") == "en"
    assert language("فیس کتنی ہے؟") == "ur"
    assert language("BS CS کی فیس کتنی ہے؟") == "ur"


def test_keywords_drop_filler_words():
    assert keywords("What is the hostel fee?") == ["hostel", "fee"]
    assert keywords("ہاسٹل کی فیس کتنی ہے؟") == ["ہاسٹل", "فیس"]


def test_chunks_keep_sentences_whole_and_overlap():
    page = " ".join(f"Rule number {n} says something useful." for n in range(40))
    chunks = chunk_page(page, max_chars=200)
    assert all(len(c) <= 200 for c in chunks)
    assert all(c.startswith("Rule") and c.endswith(".") for c in chunks)
    for before, after in zip(chunks, chunks[1:], strict=False):
        assert after.split(". ")[0].rstrip(".") in before


def test_text_without_punctuation_is_still_split():
    chunks = chunk_page("word " * 500, max_chars=300)
    assert all(len(c) <= 300 for c in chunks)
    assert sum(c.count("word") for c in chunks) >= 500
