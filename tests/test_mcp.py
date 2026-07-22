"""End-to-end over the real transport: spawn the server as a child process and
speak MCP to it, exactly as an external agent would. Needs Ollama running.

Marked `model` — run with `uv run pytest -m model`.
"""

import asyncio
import sys

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from cited_summary.fixtures import load_sources

pytestmark = pytest.mark.model


async def _run() -> None:
    sources = [s.model_dump() for s in load_sources("sources.example.json")]
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "cited_summary.mcp_server"],
    )
    async with (
        stdio_client(params) as (read, write),
        ClientSession(read, write) as session,
    ):
        await session.initialize()

        tools = await session.list_tools()
        assert len(tools.tools) == 1, "server should expose exactly 1 tool"
        assert tools.tools[0].name == "verify_claims"

        result = await session.call_tool(
            "verify_claims",
            {
                "sources": sources,
                "claims": [
                    {"text": "Fosters rescue dogs.", "sourceIds": [3]},  # supported
                    {"text": "Fosters rescue dogs.", "sourceIds": [1]},  # WRONG
                ],
            },
        )
        assert not result.isError, f"tool call errored: {result}"
        assert result.structuredContent is not None
        verifications = result.structuredContent["verifications"]

        def by_index(i: int) -> dict[str, object]:
            return next(v for v in verifications if v["claim_index"] == i)

        assert by_index(0)["verdict"] == "supported"
        assert by_index(1)["verdict"] == "unsupported"


def test_mcp_verify_claims_end_to_end():
    asyncio.run(_run())
