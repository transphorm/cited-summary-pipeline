"""MCP server: verify() exposed as a single tool, verify_claims, over stdio.

Guardrail only — generation stays this project's demo, not the reusable piece.
Renamed from mcp.ts because a module named mcp.py would shadow the mcp SDK.

stdout is the JSON-RPC channel, so the startup banner and anything human-facing
goes to stderr. The tool's structured output is snake_case (deviation #3): these
boundary models carry no camelCase aliases, unlike the internal, model-facing
Verification.
"""

import sys

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, Field

from .config import CONFIG
from .models import Claim, Source, Summary, Verdict
from .verify import verify


class McpVerification(BaseModel):
    claim_index: int = Field(description="Index into the claims array")
    verdict: Verdict
    reason: str
    quote: str = Field(
        description="Verbatim supporting substring; empty when unsupported"
    )


class VerifyClaimsResult(BaseModel):
    """Structured output for verify_claims. Alias-free -> snake_case on the wire."""

    verifications: list[McpVerification]


mcp = FastMCP("cited-summary-guardrail")


@mcp.tool(
    name="verify_claims",
    title="Verify cited claims against their sources",
    description=(
        "Grounding guardrail: for each claim, checks whether the cited source "
        "text actually supports it. A local verifier model returns a verdict "
        "plus a verbatim supporting quote, and code then re-checks that the "
        'quote literally occurs in the cited source — a "supported" verdict '
        "cannot be rubber-stamped. Returns one verdict per claim."
    ),
)
def verify_claims(sources: list[Source], claims: list[Claim]) -> VerifyClaimsResult:
    # verify() raises on backend failure (e.g. Ollama down); FastMCP turns a
    # raised error into an isError tool result for the calling agent.
    verifications = verify(sources, Summary(claims=claims))
    return VerifyClaimsResult(
        verifications=[
            McpVerification(
                claim_index=v.claim_index,
                verdict=v.verdict,
                reason=v.reason,
                quote=v.quote,
            )
            for v in verifications
        ]
    )


def main() -> None:
    # stdout is the JSON-RPC channel — anything human-facing must go to stderr.
    print(
        f"cited-summary-guardrail: verify_claims on stdio "
        f"(verifier {CONFIG.verifier_model} @ {CONFIG.base_url})",
        file=sys.stderr,
    )
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
