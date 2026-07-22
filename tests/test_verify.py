"""Model-backed golden tests: generate() structure and verify() known verdicts.

Marked `model` — deselected by default, run with `uv run pytest -m model` (needs
a running Ollama backend).
"""

import pytest

from cited_summary.fixtures import load_sources
from cited_summary.generate import generate
from cited_summary.models import Summary, Verdict
from cited_summary.verify import verify

pytestmark = pytest.mark.model

sources = load_sources("sources.example.json")


def test_generate_structure():
    summary = generate(sources)
    assert len(summary.claims) > 0, "should produce at least one claim"
    valid_ids = {s.id for s in sources}
    for c in summary.claims:
        assert len(c.text.strip()) > 0, "claim text must be non-empty"
        assert len(c.source_ids) > 0, "each claim must cite >=1 source"
        for id in c.source_ids:
            assert id in valid_ids, f"sourceId {id} must be a real source"


def test_verify_golden():
    fixed = Summary.model_validate(
        {
            "claims": [
                {
                    "text": "Works at a fintech company on payments infrastructure.",
                    "sourceIds": [1],
                },  # supported
                {
                    "text": "Volunteered in the city archives digitizing records.",
                    "sourceIds": [2],
                },  # supported
                {"text": "Fosters rescue dogs.", "sourceIds": [3]},  # supported
                # WRONG: source 1 says nothing about dogs
                {"text": "Fosters rescue dogs.", "sourceIds": [1]},
                # WRONG: not in any source
                {"text": "Has a PhD in history.", "sourceIds": [2]},
            ]
        }
    )
    expected: list[Verdict] = [
        "supported",
        "supported",
        "supported",
        "unsupported",
        "unsupported",
    ]

    results = verify(sources, fixed)
    for i, want in enumerate(expected):
        v = next((r for r in results if r.claim_index == i), None)
        assert v is not None, f"missing verification for claim {i}"
        assert v.verdict == want, (
            f"claim {i} expected {want} but got {v.verdict} ({v.reason})"
        )
