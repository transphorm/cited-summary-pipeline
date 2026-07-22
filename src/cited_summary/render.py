"""Pure: turns structured model output into the text a user sees. No LLM here.

We render the [n] markers ourselves from data — the model never writes brackets.
Rendering is a pure function of the structured data, so the same Summary +
Verifications always produces the same text.
"""

import re

from .models import GuardrailPolicy, Source, Summary, Verification

# IEEE-style placement: markers go BEFORE the claim's terminal punctuation.
# Matches everything up to a trailing run of . ! ? — [\s\S] in TS is DOTALL here.
_TERMINAL = re.compile(r"^(.*?)([.!?]+)$", re.DOTALL)


def _find_verification(
    verifications: list[Verification], claim_index: int
) -> Verification | None:
    return next((v for v in verifications if v.claim_index == claim_index), None)


def _markers(source_ids: list[int]) -> str:
    return "".join(f"[{id}]" for id in source_ids)


def _cite_sentence(text: str, suffix: str) -> str:
    """ "…infrastructure." + "[1]" -> "…infrastructure [1]." """
    trimmed = text.rstrip()
    match = _TERMINAL.match(trimmed)
    if match is None:
        return f"{trimmed} {suffix}"
    return f"{match.group(1)} {suffix}{match.group(2)}"


def render(
    sources: list[Source],
    summary: Summary,
    verifications: list[Verification],
    policy: GuardrailPolicy = "strip",
) -> str:
    lines: list[str] = []
    cited_ids: set[int] = set()

    for i, claim in enumerate(summary.claims):
        v = _find_verification(verifications, i)
        unsupported = v is not None and v.verdict == "unsupported"

        # "block": drop the whole claim if its citation failed.
        if unsupported and policy == "block":
            continue

        if unsupported and policy == "strip":
            # Default: keep the prose, remove the (failed) citation entirely.
            lines.append(claim.text)
            continue

        # "flag" and all supported claims: show the markers.
        cited_ids.update(claim.source_ids)
        badge = " ⚠ UNSUPPORTED" if unsupported else ""
        lines.append(_cite_sentence(claim.text, f"{_markers(claim.source_ids)}{badge}"))

    body = " ".join(lines)

    # Sources footer: list every source that survived into the body, in id order.
    footer = "\n".join(
        f"[{s.id}] {s.label}"
        for s in sorted(sources, key=lambda s: s.id)
        if s.id in cited_ids
    )

    return f"{body}\n\nSources:\n{footer}" if len(footer) > 0 else body
