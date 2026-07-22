"""Orchestrates generate -> verify -> render.

Returns both the rendered string and the raw structured objects so the CLI can
also print JSON.
"""

from dataclasses import dataclass

from .config import CONFIG
from .generate import generate
from .models import GuardrailPolicy, Source, Summary, Verification
from .render import render
from .verify import verify


@dataclass(frozen=True)
class PipelineResult:
    summary: Summary
    verifications: list[Verification]
    rendered: str


def pipeline(
    sources: list[Source], policy: GuardrailPolicy = CONFIG.guardrail_policy
) -> PipelineResult:
    summary = generate(sources)
    verifications = verify(sources, summary)
    rendered = render(sources, summary, verifications, policy)
    return PipelineResult(
        summary=summary, verifications=verifications, rendered=rendered
    )
