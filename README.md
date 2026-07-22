# Cited Summary Pipeline (Python)

Takes unstructured text sources about a person, produces a short summary with
numbered citations, then **independently verifies every citation** with a second
model pass. Unsupported citations are flagged, not trusted.

This is a 1:1 Python port of the TypeScript project at `../cited-summary-pipeline`
— same pipeline, same prompts, same fixtures, same golden tests. What changes is
the idiom: uv, ruff, pyright (strict), pydantic v2, pytest, a `src/` layout.

- **Build contract:** [`SPEC.md`](./SPEC.md) — what "1:1" means and where the
  port deliberately deviates.

## Quickstart

### 1. Prerequisites

- **Python 3.12+**
- **[uv](https://docs.astral.sh/uv/)** (`curl -LsSf https://astral.sh/uv/install.sh | sh`)
- **[Ollama](https://ollama.com)** for the local model (default backend)

### 2. Start the model backend

```bash
ollama serve                 # start the server (leave running)
ollama pull qwen3            # a tool-calling Qwen; verified with qwen3
ollama pull nomic-embed-text # embeddings, only needed for --rag
ollama list                  # confirm they're installed
```

Ollama exposes an OpenAI-compatible endpoint at `http://localhost:11434/v1`,
which is what `config.py` points at by default. No API key needed for local.

### 3. Install dependencies

```bash
uv sync
```

### 4. Run

```bash
uv run cited-summary                 # rendered cited summary + raw JSON
uv run cited-summary --json          # raw JSON only (summary + verifications)
uv run cited-summary --tamper        # corrupt one citation, prove the verifier catches it
uv run cited-summary --rag           # retrieve top-5 sources from a 24-doc corpus first
uv run cited-summary --rag "volunteering"   # retrieval with your own query
uv run cited-summary-eval            # verifier precision/recall over 32 labeled claims
uv run cited-summary-mcp             # expose the guardrail as an MCP tool (stdio)
```

Add `--stats` to any run for per-call token usage, or `--verbose` to see the
exact prompts sent (both print to stderr, so `--json` stays parseable).

## What you'll see

`uv run cited-summary` prints the summary with `[n]` markers (placed before each
sentence's final period, IEEE-style) and a sources footer:

```
Software engineer with 8 years of experience [1]. Currently works at a fintech
company on payments infrastructure [1]. Volunteered in the city archives ... [2].
Volunteers at an animal shelter and fosters rescue dogs [3].

Sources:
[1] LinkedIn
[2] Archives record
[3] Volunteering profile
```

A claim whose citation fails verification keeps its prose but loses its marker
(the default `strip` policy) — an uncited sentence means the guardrail rejected
its citation.

`--tamper` re-points one citation at the wrong source and renders with the
`flag` policy, so the verifier's catch is visible as `[n] ⚠ UNSUPPORTED` — the
smallest proof the guardrail works.

## MCP server — call the guardrail from other agents

The verification guardrail is the reusable half of this project: any agent that
produces cited claims can check them against sources. `mcp_server.py` exposes
exactly that — `verify()` wrapped as a single MCP tool, `verify_claims`, over
stdio. Generation is deliberately **not** exposed; it's this project's demo,
not the guardrail.

```bash
uv run cited-summary-mcp    # starts the server on stdio (needs Ollama, same as the CLI)
```

To let Claude Code call it, register it from the project directory:

```bash
claude mcp add cited-verify -- uv run --directory "$(pwd)" cited-summary-mcp
```

The tool takes `sources` (`{id, label, text}[]`) and `claims`
(`{text, sourceIds}[]`) and returns one verdict per claim —
`supported`/`unsupported`, a reason, and the verbatim supporting quote that the
code-side containment check validated. The model's verdict is never trusted
without the quote surviving that check.

`tests/test_mcp.py` (run with `-m model`) exercises this end-to-end: it spawns
the server as a child process, speaks MCP to it like an external agent would,
and asserts that a correctly-cited claim passes and a wrongly-cited one is
flagged.

## Commands

| Command                          | What it does                                       |
| -------------------------------- | -------------------------------------------------- |
| `uv run cited-summary`           | Run the pipeline on the example sources            |
| `uv run cited-summary-eval`      | Verifier precision/recall over the labeled claims  |
| `uv run cited-summary-mcp`       | Serve the guardrail as an MCP tool over stdio      |
| `uv run pytest`                  | Unit tests only (pure, instant, no model)          |
| `uv run pytest -m model`         | Model-backed golden + MCP tests (needs Ollama)     |
| `uv run pytest -m ""`            | Everything                                         |
| `uv run ruff format --check .`   | Format check (ruff)                                |
| `uv run ruff check .`            | Lint (ruff)                                        |
| `uv run pyright`                 | Type check (strict)                                |

The `npm run check` equivalent:

```bash
uv run ruff format --check . && uv run ruff check . && uv run pyright
```

## Using a hosted model instead of local

Change only `OPENAI_BASE_URL` + `OPENAI_API_KEY` + model IDs — in `config.py`
defaults or via env vars (see [`.env.example`](./.env.example)). The pipeline
code does not change, because everything speaks the OpenAI-compatible tool API.

```bash
# .env  (gitignored)
OPENAI_BASE_URL=https://your-provider/v1
OPENAI_API_KEY=sk-...
GENERATOR_MODEL=your-strong-model
VERIFIER_MODEL=your-cheap-model
EMBEDDING_MODEL=your-embedding-model
```

## Troubleshooting

- **`Connection refused` to `127.0.0.1:11434`** — Ollama isn't running. Start
  `ollama serve`.
- **`emit_summary produced invalid output twice`** — the model failed to return
  valid tool-call JSON even after a corrective retry. Use a tool-calling model at
  Q4_K_M quant or higher; tiny quants are unreliable at forced tool calls.
- **A supported claim shows `UNSUPPORTED`** — the verifier's quote didn't literally
  occur in the cited source (the code-side grounding check). Expected for a weak
  verifier model; try a stronger `VERIFIER_MODEL`.
