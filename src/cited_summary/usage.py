"""Token accounting.

llm.py records here after every model call; the CLI prints a summary with
--stats. Kept separate from llm.py so the formatting is pure and testable without
constructing a client. The module-level accumulator is the one sanctioned piece
of global state, same as the TS version.
"""

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class UsageRecord:
    model: str
    label: str  # which call: "emit_summary", "emit_verifications", "embeddings"
    prompt_tokens: int
    completion_tokens: int


_log: list[UsageRecord] = []


def record_usage(record: UsageRecord) -> None:
    _log.append(record)


def reset_usage() -> None:
    _log.clear()


def get_usage() -> Sequence[UsageRecord]:
    return tuple(_log)


def format_usage(records: Sequence[UsageRecord]) -> str:
    """Pure: per-call breakdown plus totals.

    Cost = tokens x your provider's rate; locally the "cost" is latency, which
    scales with the same numbers.
    """
    if len(records) == 0:
        return "no model calls recorded"

    lines = [
        f"{r.label} ({r.model}): {r.prompt_tokens} in / {r.completion_tokens} out"
        for r in records
    ]
    prompt_total = sum(r.prompt_tokens for r in records)
    completion_total = sum(r.completion_tokens for r in records)
    lines.append(
        f"total: {prompt_total} in / {completion_total} out "
        f"({prompt_total + completion_total} tokens, {len(records)} calls)"
    )
    return "\n".join(lines)
