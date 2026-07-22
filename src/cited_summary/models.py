"""Data shapes for the pipeline.

One pydantic model per shape — these replace BOTH the TS interfaces AND the zod
schemas. A single definition validates model tool-call output, parses fixtures,
and serializes CLI JSON. That one-model-does-both is itself a lesson of the port.

The camelCase aliases (`sourceIds`, `claimIndex`) are deliberate: the model is
shown camelCase (the few-shot and the derived tool schemas), and the fixtures
keep their original camelCase keys — but Python code and Python-produced JSON use
snake_case. `populate_by_name` lets one model bridge both worlds.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# Guardrail policy: what render() does with an unsupported citation.
GuardrailPolicy = Literal["flag", "strip", "block"]

Verdict = Literal["supported", "unsupported"]


class Source(BaseModel):
    id: int  # stable, 1-based; this is what [n] refers to
    label: str  # e.g. "LinkedIn", "Archives record"
    text: str


class Claim(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    text: str = Field(min_length=1)  # one statement in the summary
    # which sources the model says back this claim. validation_alias +
    # serialization_alias (rather than a plain `alias`) keep the constructor
    # parameter snake_case for type-checkers, while camelCase is still accepted on
    # input (fixtures, model output) and emitted in the by_alias tool schema.
    source_ids: list[int] = Field(
        validation_alias="sourceIds", serialization_alias="sourceIds", min_length=1
    )


class Summary(BaseModel):
    claims: list[Claim] = Field(min_length=1)


class Verification(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    claim_index: int = Field(  # index into Summary.claims
        validation_alias="claimIndex", serialization_alias="claimIndex"
    )
    verdict: Verdict
    reason: str  # short justification, for debugging/evals
    # Exact substring the model claims supports this claim, copied verbatim from a
    # cited source. We check IN CODE that it actually occurs there — a model can
    # fabricate a "reason" but not a substring that survives containment. May be
    # empty when the verdict is "unsupported".
    quote: str


class VerificationList(BaseModel):
    """Wrapper matching the emit_verifications tool's `{ verifications: [...] }`."""

    verifications: list[Verification] = Field(min_length=1)
