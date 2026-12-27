# Hashia: ask your documents in Urdu or English

Ask a question in either language and get a short answer, with the exact page it came from beside
it. If the documents do not contain the answer, it says so instead of guessing.

*Hashia* (حاشیہ) is the margin of a page, where commentary is written. Here it holds the evidence.

![The app answering a question in English and one in Urdu](docs/screenshot.png)

## How it works

```mermaid
flowchart LR
  subgraph add["Adding a document"]
    A[PDF page] --> B{Urdu or scanned?}
    B -- no --> C[PDF text]
    B -- yes --> D[Page image, then OCR]
    C --> E[Chunks, one page each]
    D --> E
    E --> F[(Postgres + pgvector)]
  end
  subgraph ask["Asking a question"]
    Q[Question] --> U[Made self-contained, translated]
    U --> V[Meaning search]
    U --> K[Keyword search in both languages]
    F --> V & K
    V & K --> R[Merged ranking]
    R --> L[Gemini writes an answer with citations]
    L --> X[Citations checked]
  end
```

**Stack:** Python, FastAPI, PostgreSQL with pgvector, React, Gemini API, Docker.

## Decisions worth explaining

- **Urdu PDF pages are read as images.** PDFs store Urdu as positioned letter shapes. The text
  extractors tested on the sample guide returned broken words and misplaced numbers.
- **Two searches, merged.** Vector search handles wording and works across languages. Keyword search
  is better at exact amounts and names. Reciprocal rank fusion combines them.
- **Follow-up questions are rewritten first.** "And for hostel students?" cannot be searched by
  itself. One short model call makes it complete and translates it, so keyword search covers both
  languages.
- **One spelling per word.** كتاب and کتاب look alike but are different characters, and 1,20,000,
  120,000 and ۱۲۰۰۰۰ are one number. Search text is normalised so they match.
- **No citation, no answer.** Citations to passages that do not exist are removed. An answer left
  with none is replaced by "not found".

## Results

30 test questions about two fictional sample documents (9 pages): 10 in English, 10 in Urdu, 6 where
the question and the page are in different languages, and 4 with no answer in the documents.

How often the right page came first, for the 10 Urdu questions about the Urdu guide, in offline mode:

| How the Urdu PDF was read | Vector search | Keyword search |
|---|---|---|
| The PDF's own text | 20% | 10% |
| OCR (Tesseract) | 100% | 100% |

Offline mode uses a simple spelling-based stand-in for the AI models, so it scores 0% when the
question and the page are in different languages. That needs Gemini, which has not been scored yet.
Full reports are in [`backend/evals/results`](backend/evals/results).

## Run it

You need [Python 3.12+](https://www.python.org/downloads/) and [Node 22+](https://nodejs.org).

```bash
python start.py
```

The first run asks for a free [Gemini key](https://aistudio.google.com), installs everything, adds
the sample documents and opens http://localhost:8000. A Postgres database with pgvector is built in
and keeps its data in `.hashia` in your home folder.

Without a key it runs in offline mode, which copies sentences instead of writing answers. Offline
Urdu PDFs also need [Tesseract](https://tesseract-ocr.github.io) with its Urdu language pack.

**Add your own documents** on the website, using the `ADMIN_TOKEN` from `.env`, or in a terminal.
PDF, TXT and MD files work.

```bash
cd backend
source .venv/bin/activate               # Windows: .venv\Scripts\activate
python -m app.ingest path/to/folder
```

## Test and evaluate

From `backend`, with the environment active:

```bash
pip install -r requirements-dev.txt
pytest                                  # no key or database needed
python -m app.check                     # is the key, database and OCR working?
python -m evals.run --name my-change    # score search and answers
```

To score other documents, write questions in the format of
[`questions.jsonl`](backend/evals/questions.jsonl) and pass `--file`.

## Put it online

1. Create a free [Supabase](https://supabase.com) project and copy its **Session pooler** address.
2. On [Render](https://render.com), choose **New > Blueprint** and pick this repository.
3. Enter the address as `DATABASE_URL`, and your `GEMINI_API_KEY`.
4. Find the generated `ADMIN_TOKEN` in Render's environment settings, and use it to add documents.

`docker compose up --build` runs the same container on your own computer.

## Project layout

| Path | What it does |
|---|---|
| `backend/app/extract.py` | Reads pages, with OCR for Urdu and scans |
| `backend/app/text.py` | Normalises Urdu and English, splits pages into chunks |
| `backend/app/understand.py` | Completes and translates the question |
| `backend/app/search.py` | Vector and keyword search, merged |
| `backend/app/answer.py` | Writes the answer and checks its citations |
| `backend/evals/` | Test questions, scoring and saved reports |
| `frontend/src/` | The React website |

## Limits

- OCR can misread a digit, so each citation links to the original page for checking.
- Follow-up questions use the last three answers only.
- The sample documents are fictional, and 30 questions are too few to prove much.
- Text sent to Gemini's free tier may be used by Google to improve its products. Use public
  documents only.

## License

[MIT](LICENSE)
