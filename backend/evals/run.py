"""Score the assistant on a fixed set of questions.

    python -m evals.run --search-only          compare search methods (few AI calls)
    python -m evals.run                        also score the written answers

Each line of questions.jsonl has:
    doc    part of the title of the document that holds the answer, or null if none does
    pages  the page or pages that hold the answer
    facts  what a correct answer must contain; "4|four" means either is fine
"""

import argparse
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

from app import ai
from app.answer import answer
from app.config import settings
from app.db import connect, init_schema
from app.search import Passage, search
from app.text import language, normalise
from app.understand import understand

HERE = Path(__file__).parent
TRANSLATED = "hybrid + translation"
GROUPS = {
    "en": "English question, English page",
    "ur": "Urdu question, Urdu page",
    "x": "Question and page in different languages",
    "none": "Not in the documents",
}


def percent(values: list[bool | float]) -> str:
    return f"{100 * sum(values) / len(values):.0f}%" if values else "n/a"


def right_page(p: Passage, item: dict) -> bool:
    return item["doc"] in p.title.lower() and p.page in item["pages"]


def has_facts(text: str, facts: list[str]) -> bool:
    """Whole-word match, so the fact "5" is not satisfied by "25". Citations do not count."""
    text = normalise(re.sub(r"\[\d+\]", " ", text))
    return all(
        any(
            re.search(rf"(?<![\w.]){re.escape(normalise(option))}(?!\w|\.\d)", text)
            for option in fact.split("|")
        )
        for fact in facts
    )


def score_search(items: list[dict], mode: str, pause: float) -> dict[str, list[int]]:
    """For each question, the rank of the first passage from the right page (0 means missed)."""
    ranks: dict[str, list[int]] = {}
    for item in items:
        if mode == TRANSLATED:
            query = understand(item["question"])
            passages = search(query.question, "hybrid", query.keyword_texts)
        else:
            passages = search(item["question"], mode)
        rank = next((n for n, p in enumerate(passages, 1) if right_page(p, item)), 0)
        ranks.setdefault(item["id"].split("-")[0], []).append(rank)
        if mode != "keyword":
            time.sleep(pause)
    return ranks


def search_table(results: dict[str, dict[str, list[int]]]) -> list[str]:
    lines = [
        "| Search | Questions | Right page first | Right page in top 6 | MRR |",
        "|---|---|---|---|---|",
    ]
    for mode, groups in results.items():
        everything = [r for ranks in groups.values() for r in ranks]
        rows = {"All": everything} | {GROUPS[g]: ranks for g, ranks in groups.items()}
        for name, ranks in rows.items():
            mrr = sum(1 / r for r in ranks if r) / len(ranks)
            lines.append(
                f"| {mode} | {name} | {percent([r == 1 for r in ranks])} "
                f"| {percent([r > 0 for r in ranks])} | {mrr:.2f} |"
            )
    return lines


def score_answers(items: list[dict], pause: float) -> tuple[list[str], list[dict]]:
    details = []
    for item in items:
        started = time.perf_counter()
        result = answer(item["question"])
        row = {
            "id": item["id"],
            "question": item["question"],
            "answer": result.text,
            "seconds": round(time.perf_counter() - started, 2),
        }
        if item["doc"] is None:
            row["correct"] = not result.found
        else:
            row["correct"] = result.found and has_facts(result.text, item["facts"])
            row["cited_right_page"] = any(right_page(p, item) for p in result.sources)
            row["wrongly_refused"] = not result.found
        row["right_language"] = language(result.text) == language(item["question"])
        details.append(row)
        print(f"  {'pass' if row['correct'] else 'FAIL'}  {item['id']}  {row['answer'][:90]}")
        time.sleep(pause)

    lines = [
        "| Questions | Count | Correct | Cites the right page | Answers in the right language |",
        "|---|---|---|---|---|",
    ]
    for prefix, name in GROUPS.items():
        rows = [d for d in details if d["id"].startswith(prefix + "-")]
        if rows:
            cited = [d["cited_right_page"] for d in rows if "cited_right_page" in d]
            lines.append(
                f"| {name} | {len(rows)} | {percent([d['correct'] for d in rows])} "
                f"| {percent(cited)} | {percent([d['right_language'] for d in rows])} |"
            )
    return lines, details


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows terminals cannot print Urdu otherwise
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", type=Path, default=HERE / "questions.jsonl")
    parser.add_argument("--search-only", action="store_true")
    parser.add_argument("--pause", type=float, help="seconds between AI calls (default 7)")
    parser.add_argument("--name", default="run", help="a label for the saved report")
    args = parser.parse_args()
    pause = args.pause if args.pause is not None else (0 if settings.offline else 7)

    items = [json.loads(x) for x in args.file.read_text(encoding="utf-8").splitlines() if x.strip()]
    init_schema()
    with connect() as conn:
        docs = conn.execute(
            "select title, reader from documents where status = 'ready' and embed_model = %s",
            (ai.embed_model_id(),),
        ).fetchall()
    answerable = [i for i in items if i["doc"]]
    missing = {
        i["doc"] for i in answerable if not any(i["doc"] in d["title"].lower() for d in docs)
    }
    if missing:
        raise SystemExit(f"Add these documents first (python -m app.ingest): {sorted(missing)}")

    report = [f"# Evaluation: {args.name}", "", f"- Date: {datetime.now():%Y-%m-%d %H:%M}"]
    report.append(f"- Questions: {len(items)} ({len(items) - len(answerable)} have no answer)")
    report.append(f"- Embeddings: {ai.embed_model_id()}")
    if not args.search_only:
        writer = "offline mode (copies a sentence)" if settings.offline else settings.chat_model
        report.append(f"- Answers written by: {writer}")
    report += [f"- {d['title']}: read with {d['reader']}" for d in docs]

    modes = ["vector", "keyword", "hybrid"]
    if not settings.offline:
        modes.append(TRANSLATED)  # what the app really does
    results = {mode: score_search(answerable, mode, pause) for mode in modes}
    report += ["", "## Search", "", *search_table(results)]

    details: list[dict] = []
    if not args.search_only:
        table, details = score_answers(items, pause)
        report += ["", "## Answers", "", *table]
        failures = [d for d in details if not d["correct"]]
        if failures:
            report += ["", "## Wrong answers", ""]
            report += [f"- **{d['id']}** {d['question']}\n  - {d['answer']}" for d in failures]

    text = "\n".join(report) + "\n"
    folder = HERE / "results"
    folder.mkdir(exist_ok=True)
    (folder / f"{args.name}.md").write_text(text, encoding="utf-8")
    if details:
        (folder / f"{args.name}.json").write_text(
            json.dumps(details, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    print("\n" + text + f"\nSaved to evals/results/{args.name}.md")


if __name__ == "__main__":
    main()
