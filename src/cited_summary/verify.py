"""Verification guardrail: independently check each citation, then re-check in code.

The verifier sees ONLY the cited source(s) per claim, returns a verdict + a
verbatim supporting quote, and code re-checks that the quote literally occurs in
the cited source. A model can fabricate a "reason" but not a substring that
survives containment — so code has the final say on every "supported" verdict.
"""

import re

from openai.types.chat import ChatCompletionToolParam

from .config import CONFIG
from .llm import call_tool
from .models import Source, Summary, Verification, VerificationList

_emit_verifications: ChatCompletionToolParam = {
    "type": "function",
    "function": {
        "name": "emit_verifications",
        "description": (
            "Return one verdict per claim: does the cited source text support the claim?"
        ),
        "parameters": VerificationList.model_json_schema(by_alias=True),
    },
}


def _format_for_verification(sources: list[Source], summary: Summary) -> str:
    """Show ONLY the cited sources for each claim — not the whole set.

    This is the independent grounding check: does *this* source say *this*?
    """
    by_id = {s.id: s for s in sources}
    blocks: list[str] = []
    for i, claim in enumerate(summary.claims):
        cited = "\n".join(
            f"Source [{id}] ({by_id[id].label}):\n{by_id[id].text}"
            if id in by_id
            else f"Source [{id}]: (NO SUCH SOURCE)"
            for id in claim.source_ids
        )
        blocks.append(f'Claim {i}: "{claim.text}"\nCited source(s):\n{cited}')
    return "\n\n---\n\n".join(blocks)


_SYSTEM = " ".join(
    [
        "You are a strict grounding checker.",
        "For each claim you are shown ONLY the source(s) it cites. That text is the",
        "ONLY evidence you may use — ignore any outside knowledge and any other claim.",
        'Answer "supported" ONLY if the cited source text itself states or clearly',
        "entails the claim. Copy the exact supporting substring, verbatim, into `quote`.",
        'If the cited source does not contain support, answer "unsupported" and set',
        "`quote` to an empty string. Never quote text that is not present in the source",
        "shown for that claim.",
    ]
)


def _normalize(s: str) -> str:
    """Collapse whitespace and lowercase, so quote punctuation/casing differences
    don't cause false substring failures — forgiving, but still honest.
    """
    return re.sub(r"\s+", " ", s.lower()).strip()


def _ground_verdict(
    raw: Verification, sources: list[Source], summary: Summary
) -> Verification:
    """The hard guardrail: a claimed supporting quote must ACTUALLY occur in one of
    the claim's cited sources, or we override "supported" to "unsupported".
    """
    if raw.verdict != "supported":
        return raw

    if not 0 <= raw.claim_index < len(summary.claims):
        return raw.model_copy(
            update={
                "verdict": "unsupported",
                "reason": f"claimIndex {raw.claim_index} does not exist",
            }
        )

    claim = summary.claims[raw.claim_index]
    by_id = {s.id: s for s in sources}
    cited_text = " ".join(
        _normalize(by_id[id].text) if id in by_id else "" for id in claim.source_ids
    )

    quote = _normalize(raw.quote)
    grounded = len(quote) > 0 and quote in cited_text

    if grounded:
        return raw
    reason = (
        "model reported supported but supplied no supporting quote"
        if len(raw.quote.strip()) == 0
        else f'quoted evidence not found in cited source: "{raw.quote}"'
    )
    return raw.model_copy(update={"verdict": "unsupported", "reason": reason})


def verify(sources: list[Source], summary: Summary) -> list[Verification]:
    """Batch all claims into a single call on the cheap model. Every "supported"
    verdict is then re-checked in code against the cited source text.
    """
    result = call_tool(
        CONFIG.verifier_model,
        _emit_verifications,
        [
            {"role": "system", "content": _SYSTEM},
            {"role": "user", "content": _format_for_verification(sources, summary)},
        ],
        VerificationList,
    )
    return [_ground_verdict(v, sources, summary) for v in result.verifications]
