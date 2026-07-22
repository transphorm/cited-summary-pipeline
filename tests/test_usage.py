"""Token accounting: recording, reset, and pure formatting."""

from cited_summary.usage import (
    UsageRecord,
    format_usage,
    get_usage,
    record_usage,
    reset_usage,
)


def test_record_and_reset():
    reset_usage()
    assert len(get_usage()) == 0

    record_usage(
        UsageRecord(
            model="qwen3", label="emit_summary", prompt_tokens=100, completion_tokens=40
        )
    )
    record_usage(
        UsageRecord(
            model="nomic-embed-text",
            label="embeddings",
            prompt_tokens=25,
            completion_tokens=0,
        )
    )
    assert len(get_usage()) == 2

    reset_usage()
    assert len(get_usage()) == 0


def test_format_usage():
    assert format_usage([]) == "no model calls recorded"

    out = format_usage(
        [
            UsageRecord(
                model="qwen3",
                label="emit_summary",
                prompt_tokens=100,
                completion_tokens=40,
            ),
            UsageRecord(
                model="qwen3",
                label="emit_verifications",
                prompt_tokens=200,
                completion_tokens=60,
            ),
        ]
    )
    assert "emit_summary (qwen3): 100 in / 40 out" in out
    assert "total: 300 in / 100 out (400 tokens, 2 calls)" in out
