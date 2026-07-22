"""Fixtures are inputs to model calls — a broken fixture fails silently as a weird
eval score, so sanity-check them in code instead. Exact counts (3 / 24 sources,
32 claims of which 20 unsupported) are the golden values from the TS repo.
"""

from cited_summary.eval_run import load_labeled
from cited_summary.fixtures import load_sources
from cited_summary.models import Source


def _check_sources(name: str, sources: list[Source]) -> None:
    seen: set[int] = set()
    for s in sources:
        assert isinstance(s.id, int) and s.id >= 1, f"{name}: id >= 1"
        assert s.id not in seen, f"{name}: duplicate id {s.id}"
        seen.add(s.id)
        assert len(s.label.strip()) > 0, f"{name}: label non-empty"
        assert len(s.text.strip()) > 0, f"{name}: text non-empty"


def test_example_sources():
    sources = load_sources("sources.example.json")
    _check_sources("sources.example", sources)
    assert len(sources) == 3


def test_rag_sources():
    sources = load_sources("sources.rag.json")
    _check_sources("sources.rag", sources)
    assert len(sources) == 24


def test_eval_labeled():
    labeled = load_labeled()
    valid_ids = {s.id for s in load_sources("sources.example.json")}
    unsupported = 0

    for i, ex in enumerate(labeled):
        assert len(ex.claim.text.strip()) > 0, f"#{i}: claim text non-empty"
        assert len(ex.claim.source_ids) > 0, f"#{i}: cites >=1 source"
        for id in ex.claim.source_ids:
            assert id in valid_ids, f"#{i}: sourceId {id} exists in fixture"
        assert ex.expected in ("supported", "unsupported"), f"#{i}: valid verdict"
        assert len(ex.category.strip()) > 0, f"#{i}: category non-empty"
        if ex.expected == "unsupported":
            unsupported += 1

    # Both classes must be represented or precision/recall are meaningless.
    assert unsupported >= 5
    assert len(labeled) - unsupported >= 5
    # Exact golden counts.
    assert len(labeled) == 32
    assert unsupported == 20
