"""Generate + attribute: one forced tool call -> a guaranteed structured Summary.

Summarize ONLY from the sources; list supporting source id(s) per claim. The
tool's JSON Schema is derived FROM the pydantic model (single source of truth),
not hand-written alongside a separate validator.
"""

import json

from openai.types.chat import ChatCompletionToolParam

from .config import CONFIG
from .llm import call_tool
from .models import Source, Summary

# Derived from the model (deviation #2): model_json_schema is the tool's schema
# AND the validator. by_alias -> the model sees `sourceIds`, matching the few-shot.
_emit_summary: ChatCompletionToolParam = {
    "type": "function",
    "function": {
        "name": "emit_summary",
        "description": "Return the summary with per-claim source citations.",
        "parameters": Summary.model_json_schema(by_alias=True),
    },
}


def _format_sources(sources: list[Source]) -> str:
    return "\n\n".join(f"Source [{s.id}] ({s.label}):\n{s.text}" for s in sources)


_SYSTEM = " ".join(
    [
        "You summarize a person from the provided sources ONLY.",
        "For each claim, list the id(s) of the source(s) that directly support it.",
        "Do not use outside knowledge. Do not invent facts.",
        "Prefer one focused claim per source. Keep each claim to a single sentence.",
    ]
)

# Few-shot: one worked example pins down claim granularity and id usage far more
# reliably than instructions alone, especially for small local models. The JSON is
# emitted compactly (no spaces) to match the TS few-shot byte-for-byte.
_FEW_SHOT = "\n".join(
    [
        "Example.",
        "Source [1] (Bio):\nMaria is a pediatric nurse in Lisbon. She paints watercolors.",
        "Source [2] (Race results):\nFinished the 2023 city half-marathon.",
        "Correct emit_summary arguments:",
        json.dumps(
            {
                "claims": [
                    {"text": "Works as a pediatric nurse in Lisbon.", "sourceIds": [1]},
                    {"text": "Paints watercolors.", "sourceIds": [1]},
                    {"text": "Ran a half-marathon in 2023.", "sourceIds": [2]},
                ]
            },
            separators=(",", ":"),
        ),
    ]
)


def generate(sources: list[Source]) -> Summary:
    return call_tool(
        CONFIG.generator_model,
        _emit_summary,
        [
            {"role": "system", "content": f"{_SYSTEM}\n\n{_FEW_SHOT}"},
            {"role": "user", "content": _format_sources(sources)},
        ],
        Summary,
    )
