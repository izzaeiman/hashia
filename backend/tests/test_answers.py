from app.answer import tidy_citations
from app.search import Passage, fuse
from evals.run import has_facts


def passage(n: int) -> Passage:
    return Passage(n, "doc", "Doc", "doc.pdf", n, f"text {n}")


def test_citations_are_renumbered_and_invented_ones_removed():
    passages = [passage(n) for n in range(1, 5)]
    text, sources = tidy_citations("Rent is 45,000 [3]. The gate shuts at 10 [1, 9][3].", passages)
    assert text == "Rent is 45,000 [1]. The gate shuts at 10 [2][1]."
    assert [p.id for p in sources] == [3, 1]


def test_a_passage_found_by_both_searches_wins():
    a, b, c = passage(1), passage(2), passage(3)
    assert [p.id for p in fuse([[a, b], [c, passage(2)]])][0] == 2


def test_fact_check_matches_whole_numbers_only():
    assert has_facts("The fee is Rs. 1,500 [2].", ["1500"])
    assert has_facts("فیس ۱۵۰۰ روپے ہے", ["1500"])
    assert not has_facts("Within 25 days", ["5"])
    assert not has_facts("See the handbook [5]", ["5"])
