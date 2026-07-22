"""The one seam that touches a model. Everything else is provider-agnostic.

call_tool() forces a single named tool call, parses its JSON-string arguments,
validates against a pydantic model, and retries ONCE on failure — feeding the bad
output and the validation error back so the model can correct, rather than
re-rolling the same prompt and missing the same way. A second miss raises loudly.
"""

import json
import sys

from openai import OpenAI
from openai.types.chat import (
    ChatCompletionMessageParam,
    ChatCompletionToolParam,
)
from pydantic import BaseModel, ValidationError

from .config import CONFIG
from .usage import UsageRecord, record_usage

_client = OpenAI(
    base_url=CONFIG.base_url,
    api_key=CONFIG.api_key,  # ignored locally, but must be non-empty
)

# --verbose: print exactly what we send. stderr, so --json stdout stays clean.
_verbose = False


def set_verbose(v: bool) -> None:
    global _verbose
    _verbose = v


def _log_verbose(header: str, body: str) -> None:
    if _verbose:
        print(f"[verbose] {header}\n{body}\n", file=sys.stderr)


def call_tool[T: BaseModel](
    model: str,
    tool: ChatCompletionToolParam,
    messages: list[ChatCompletionMessageParam],
    schema: type[T],
) -> T:
    tool_name = tool["function"]["name"]

    def attempt(
        msgs: list[ChatCompletionMessageParam],
    ) -> tuple[T | None, str, str | None]:
        _log_verbose(
            f"-> {model} {tool_name}",
            "\n\n".join(f"[{m['role']}]\n{m.get('content')}" for m in msgs),
        )
        res = _client.chat.completions.create(
            model=model,
            tools=[tool],
            tool_choice={"type": "function", "function": {"name": tool_name}},
            messages=msgs,
        )

        if res.usage is not None:
            record_usage(
                UsageRecord(
                    model=model,
                    label=tool_name,
                    prompt_tokens=res.usage.prompt_tokens,
                    completion_tokens=res.usage.completion_tokens,
                )
            )

        tool_calls = res.choices[0].message.tool_calls
        call = tool_calls[0] if tool_calls else None
        # Narrow off the custom-tool variant (which has no `.function`).
        raw = (
            call.function.arguments
            if call is not None and call.type == "function"
            else ""
        )
        try:
            parsed = json.loads(raw)  # arguments is a JSON STRING
            return schema.model_validate(parsed), raw, None
        except (json.JSONDecodeError, ValidationError) as e:
            return None, raw, str(e)

    value, raw, error = attempt(messages)
    if value is not None:
        return value

    # Corrective retry: show the model what it produced and why it was rejected.
    retry_messages: list[ChatCompletionMessageParam] = [
        *messages,
        {
            "role": "system",
            "content": (
                f"Your previous {tool_name} call did not match the required schema.\n"
                f"You returned: {raw}\n"
                f"Validation error: {error}\n"
                f"Call {tool_name} again with arguments that satisfy the schema exactly."
            ),
        },
    ]
    value, raw, error = attempt(retry_messages)
    if value is not None:
        return value

    # Second miss fails loudly — this is a real signal, not something to swallow.
    raise RuntimeError(
        f"{tool_name} produced invalid output twice. "
        f"Last error: {error}\nLast raw: {raw}"
    )


def embed(texts: list[str]) -> list[list[float]]:
    """Embeddings for retrieval. Same OpenAI-compatible seam; Ollama serves this
    via `ollama pull nomic-embed-text`. Returned in input order.
    """
    preview = ", ".join(json.dumps(t[:60]) for t in texts)
    _log_verbose(
        f"-> {CONFIG.embedding_model} embeddings",
        f"{len(texts)} texts: {preview}",
    )
    res = _client.embeddings.create(model=CONFIG.embedding_model, input=texts)
    record_usage(
        UsageRecord(
            model=CONFIG.embedding_model,
            label="embeddings",
            prompt_tokens=res.usage.prompt_tokens,
            completion_tokens=0,  # embeddings have no completion side
        )
    )
    return [d.embedding for d in sorted(res.data, key=lambda d: d.index)]
