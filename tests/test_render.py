"""render() is pure — exact-string golden tests ported verbatim from the TS repo."""

from cited_summary.fixtures import load_sources
from cited_summary.models import Summary, Verification
from cited_summary.render import render

sources = load_sources("sources.example.json")

summary = Summary.model_validate(
    {
        "claims": [
            {
                "text": "Works at a fintech company on payments infrastructure.",
                "sourceIds": [1],
            },
            {
                "text": "Volunteered in the city archives digitizing records.",
                "sourceIds": [2],
            },
            {"text": "Fosters rescue dogs.", "sourceIds": [3]},
            {"text": "Fosters rescue dogs.", "sourceIds": [1]},  # unsupported
            {"text": "Has a PhD in history.", "sourceIds": [2]},  # unsupported
        ]
    }
)

verifications = [
    Verification(claim_index=0, verdict="supported", reason="", quote=""),
    Verification(claim_index=1, verdict="supported", reason="", quote=""),
    Verification(claim_index=2, verdict="supported", reason="", quote=""),
    Verification(claim_index=3, verdict="unsupported", reason="", quote=""),
    Verification(claim_index=4, verdict="unsupported", reason="", quote=""),
]

FOOTER = "Sources:\n[1] LinkedIn\n[2] Archives record\n[3] Volunteering profile"


def test_strip_is_default():
    expected = (
        "Works at a fintech company on payments infrastructure [1]. "
        "Volunteered in the city archives digitizing records [2]. "
        "Fosters rescue dogs [3]. "
        "Fosters rescue dogs. "  # citation dropped, prose kept
        "Has a PhD in history."  # citation dropped, prose kept
        f"\n\n{FOOTER}"
    )
    assert render(sources, summary, verifications) == expected
    # strip must be the default policy.
    assert render(sources, summary, verifications, "strip") == expected


def test_flag():
    expected = (
        "Works at a fintech company on payments infrastructure [1]. "
        "Volunteered in the city archives digitizing records [2]. "
        "Fosters rescue dogs [3]. "
        "Fosters rescue dogs [1] ⚠ UNSUPPORTED. "
        "Has a PhD in history [2] ⚠ UNSUPPORTED."
        f"\n\n{FOOTER}"
    )
    assert render(sources, summary, verifications, "flag") == expected


def test_block():
    expected = (
        "Works at a fintech company on payments infrastructure [1]. "
        "Volunteered in the city archives digitizing records [2]. "
        "Fosters rescue dogs [3]."
        f"\n\n{FOOTER}"
    )
    assert render(sources, summary, verifications, "block") == expected


def test_marker_placement_edge_cases():
    edge = Summary.model_validate(
        {
            "claims": [
                {"text": "Cites two sources at once.", "sourceIds": [1, 2]},
                {"text": "Has no terminal punctuation", "sourceIds": [3]},
                {"text": "Won a hackathon!", "sourceIds": [1]},
                {
                    "text": "Trailing whitespace after the period.  ",
                    "sourceIds": [2],
                },
            ]
        }
    )
    ok = [
        Verification(claim_index=i, verdict="supported", reason="", quote="")
        for i in range(len(edge.claims))
    ]
    out = render(sources, edge, ok)
    assert out.startswith(
        "Cites two sources at once [1][2]. Has no terminal punctuation [3] "
        "Won a hackathon [1]! Trailing whitespace after the period [2]."
    ), f"unexpected marker placement: {out}"
