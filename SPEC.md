# SPEC - Cited Summary Pipeline (Python)

## What this is

A 1:1 Python port of the TypeScript project at `../cited-summary-pipeline`
(same parent directory — read its CLAUDE.md, ARCHITECTURE.md, and src/ before
writing any code; the TS repo is the reference implementation and the source
of truth for behavior).

Same system: a CLI that takes unstructured text sources about a person,
produces a short summary with numbered citations ([1], [2], [3]), then
independently verifies every citation with a second model pass. Unsupported
citations are flagged, not trusted. Plus the same v2 features (--rag, eval,
--stats, --verbose) and the MCP server exposing the guardrail.

This is a learning project with a specific goal: build the SAME system twice
so the language differences stand out. The pipeline design is already settled —
do not redesign it. What's new here is the Python idioms: uv, ruff, pyright,
pydantic, pytest, src layout. When a choice arises, prefer "how modern Python
does it" over literal transliteration of the TS code.

## The core idea (unchanged — restated so this file stands alone)

Citations from an LLM are a CLAIM, not proof. The pipeline is two problems:

1. Attribution: the model returns structured JSON (forced tool call) saying
   which source backs each claim. We render [n] markers ourselves.
2. Verification: a separate model call checks each claim against ONLY its
   cited sources, returns a verdict + a verbatim supporting quote, and code
   re-checks that the quote literally occurs in the cited source. A
   "supported" verdict cannot be rubber-stamped. This step IS the guardrail.

## Parity contract (what "1:1" means)

These must behave identically to the TS version:

- All CLI flags and their composition: --json, --tamper, --rag [query],
  --stats, --verbose.
- The three guardrail policies (flag / strip / block), default "strip",
  --tamper forces "flag".
- Rendering: IEEE-style [n] before terminal punctuation, Sources footer,
  never edit claim text. The TS render tests are golden — port their
  expected strings verbatim.
- Prompts: copy the generator system prompt (incl. few-shot example) and the
  verifier system prompt from the TS source, word for word. Prompt drift
  would invalidate the cross-language comparison.
- Fixtures: copy all three JSON files byte-for-byte from
  ../cited-summary-pipeline/src/fixtures/ (sources.example.json,
  sources.rag.json, eval.labeled.json).
- Corrective retry in the LLM client: on a schema-validation miss, feed the
  bad output + validation error back and ask the model to correct; a second
  miss raises loudly.
- Code-side grounding in verify: normalize (lowercase, collapse whitespace),
  then require the quote to be a substring of the claim's cited source text;
  otherwise override the verdict to "unsupported".
- MCP server: one tool, verify_claims, over stdio. Guardrail only — no
  generation tool.
- Eval: precision/recall/f1 over the same 32 labeled claims, reporting every
  misprediction. Not pass/fail.

## Non-goals

Same as the TS project: no web UI, no database, no server beyond MCP stdio,
no vector DB, no streaming, no agents, no fine-tuning. Additionally for this
port: no asyncio (the sync openai client keeps the code simpler and the
pipeline is sequential anyway), no LLM framework (no langchain etc.), no
CLI framework (argparse is enough).

## Tech stack ("SF best practices", 2026 edition)

- Python 3.12+.
- uv for everything project-shaped: `uv init`, `uv add`, `uv run`, lockfile.
  Never pip, never a hand-managed venv. (If uv is missing on the machine:
  `curl -LsSf https://astral.sh/uv/install.sh | sh`.)
- src layout: package `cited_summary` under `src/`.
- ruff for BOTH lint and format (it replaces black + flake8 + isort).
- pyright in strict mode for type checking. Type hints on every function
  signature — this is the `tsc --noEmit` of the port.
- pydantic v2 for all data models and validation (the zod of this port).
  Models replace the TS interfaces AND the zod schemas — one definition
  serves both roles, which is itself a lesson of the port.
- openai package as the model client, same reason as TS: it speaks the
  OpenAI-compatible API that Ollama exposes. Only baseURL differs between
  providers.
- mcp (the official Python SDK, `uv add "mcp[cli]"`) for the server, using
  FastMCP + the @mcp.tool() decorator.
- pytest for tests (see Deliberate deviations).
- python-dotenv, loaded in config.py, so `.env` works like the TS docs imply.

## Models + how to run them

Identical to the TS project: Ollama at http://localhost:11434/v1, generator
and verifier both `qwen3` by default (config keeps them as SEPARATE settings
because the strong-generates / cheap-verifies split is a deliberate design
point), embeddings via `nomic-embed-text` for --rag. Env overrides:
OPENAI_BASE_URL, OPENAI_API_KEY, GENERATOR_MODEL, VERIFIER_MODEL,
EMBEDDING_MODEL. Local needs no key; hosted keys go in .env (gitignored),
.env.example is committed.

## Conversion map

| TypeScript                   | Python                             | Notes                                                    |
| ---------------------------- | ---------------------------------- | -------------------------------------------------------- |
| types.ts                     | models.py                          | pydantic BaseModel: Source, Claim, Summary, Verification; GuardrailPolicy = Literal["flag","strip","block"] |
| config.ts                    | config.py                          | frozen dataclass or pydantic-settings; env + defaults    |
| llm.ts                       | llm.py                             | call_tool() forced tool call + pydantic validate + corrective retry; embed(); set_verbose(); usage recording |
| generate.ts                  | generate.py                        | emit_summary tool, few-shot prompt copied verbatim       |
| verify.ts                    | verify.py                          | emit_verifications + code-side grounding (normalize + substring containment) |
| render.ts                    | render.py                          | pure; port golden behavior exactly                       |
| retrieve.ts                  | retrieve.py                        | cosine_similarity + rank_by_similarity pure (stdlib math, no numpy — corpus is tiny, and pure functions are the point) |
| usage.ts                     | usage.py                           | module-level accumulator + pure formatting               |
| metrics.ts                   | metrics.py                         | pure precision/recall/f1                                 |
| eval.ts                      | eval_run.py                        | RENAMED: eval is a Python builtin; never shadow it       |
| pipeline.ts                  | pipeline.py                        | generate -> verify -> render orchestration               |
| cli.ts                       | cli.py                             | argparse; main() is the console-script entry point       |
| mcp.ts                       | mcp_server.py                      | RENAMED: a module named mcp.py would shadow the mcp SDK package |
| src/fixtures/*.json          | src/cited_summary/fixtures/*.json  | copied byte-for-byte; loaded via importlib.resources     |
| test/*.test.ts               | tests/test_*.py                    | pytest; model-backed tests get @pytest.mark.model        |

## Deliberate deviations from 1:1 (each is a Python lesson, list is closed)

1. pytest instead of hand-rolled assert scripts. In TS we avoided a test
   framework; in Python pytest IS the ecosystem default and fixtures/marks
   are the idiom worth learning. Unit tests stay pure and instant;
   model-backed tests are marked `model` and deselected by default.
2. One pydantic model per shape instead of interface + zod schema pairs.
   Where TS validated tool-call JSON with zod against a hand-written JSON
   Schema in the tool definition, Python derives the tool's JSON Schema FROM
   the pydantic model (model_json_schema()) — single source of truth.
3. snake_case throughout (source_ids, claim_index) in code and JSON produced
   by Python. The fixture files keep their original camelCase keys; pydantic
   models bridge with populate_by_name + camelCase aliases. This mismatch is
   deliberately kept visible — cross-language data compatibility is a lesson.
4. Sync, not async. TS is async by nature; Python doesn't have to be. The
   openai sync client and a sequential pipeline read cleaner.
5. Console scripts via [project.scripts] instead of npm scripts. Lint,
   format, and typecheck are documented uv commands, not wrapper scripts.

Anything else that differs from the TS behavior is a bug in the port.

## CLI behavior (uv equivalents)

- `uv run cited-summary` -> rendered output + raw JSON (example sources).
- `uv run cited-summary --json` -> raw JSON only.
- `uv run cited-summary --tamper` -> corrupt one claim's source ids,
  re-verify, render with "flag" so the catch is visible.
- `uv run cited-summary --rag ["query"]` -> top-5 retrieval over the 24-source
  corpus; ranking printed to stderr. Flags compose.
- `--stats` / `--verbose` -> stderr, so --json stdout stays parseable.
- `uv run cited-summary-eval` -> verifier precision/recall over labeled set.
- `uv run cited-summary-mcp` -> MCP server on stdio.

[project.scripts]: cited-summary = "cited_summary.cli:main",
cited-summary-eval = "cited_summary.eval_run:main",
cited-summary-mcp = "cited_summary.mcp_server:main".

## File layout

```
cited-summary-pipeline-py/
  SPEC.md              # this file — the build contract
  CLAUDE.md            # pointer stub only (the tooling auto-loads this name)
  README.md            # quickstart for humans; port the TS README's structure
  pyproject.toml       # metadata, deps, [project.scripts], ruff + pyright config
  uv.lock
  .python-version
  .gitignore           # .venv, .env, __pycache__, .pytest_cache, etc.
  .env.example
  src/cited_summary/
    __init__.py
    models.py
    config.py
    llm.py
    generate.py
    verify.py
    render.py
    retrieve.py
    usage.py
    metrics.py
    eval_run.py
    pipeline.py
    cli.py
    mcp_server.py
    fixtures/sources.example.json
    fixtures/sources.rag.json
    fixtures/eval.labeled.json
  tests/
    test_render.py
    test_retrieve.py
    test_metrics.py
    test_usage.py
    test_fixtures.py
    test_verify.py     # @pytest.mark.model
    test_mcp.py        # @pytest.mark.model, spawns server over stdio
```

## Tests

- `uv run pytest` — unit tests only (pyproject sets addopts
  `-m "not model"` so the default run needs no Ollama).
- `uv run pytest -m model` — model-backed golden tests: generate() structure,
  verify() known verdicts, MCP end-to-end (spawn the server as a subprocess
  via the mcp SDK's stdio client, list tools, call verify_claims with one
  correctly-cited and one wrongly-cited claim).
- `uv run pytest -m ""` — everything.
- Port the TS golden tests' expected values exactly: render policy strings,
  marker placement edge cases, cosine/rank math, metrics numbers, fixture
  sanity checks (3 / 24 sources, 32 claims of which 20 unsupported).

Checks (the `npm run check` equivalent):
`uv run ruff format --check . && uv run ruff check . && uv run pyright`

## Implementation notes to preserve (the hard-won parts)

1. Corrective retry (llm.py): never blindly re-roll a failed tool call —
   append the bad output and the pydantic ValidationError text, ask the model
   to correct, and raise loudly on a second miss.
2. Code-side grounding (verify.py): the model can fabricate a "reason" but
   not a substring that survives containment against the cited source. Code
   has the final say on every "supported" verdict.
3. stdout discipline: --json output is the ONLY thing on stdout for the CLI;
   stats/verbose/retrieval-ranking go to stderr. For the MCP server stdout is
   the JSON-RPC channel — anything human-facing must go to stderr (in Python
   that includes accidental print() calls; there are none).
4. Verifier sees ONLY the cited source(s) per claim, never the whole set.

## Python-specific gotchas (check these before debugging anything else)

- Never name a module mcp.py (shadows the SDK) or eval.py (builtin).
- Tool-call `arguments` arrives as a JSON STRING — json.loads first, then
  pydantic model_validate.
- pydantic v2 API only (model_validate, model_json_schema, model_dump);
  no v1 idioms.
- Load fixtures with importlib.resources (files(cited_summary) / "fixtures"),
  not path math from __file__ — it survives packaging.
- ruff and pyright both configured in pyproject.toml; no separate config
  files.

## Conventions

- Type hints on everything; pyright strict must pass. No `Any` in committed
  code, no `# type: ignore` without a reason comment.
- Keep all model calls inside llm.py so the rest is deterministic and
  testable.
- Comments explain WHY, not what. Keep them short.
- Pure functions stay pure: render, retrieve math, metrics, usage formatting
  take data in, return data out, touch nothing global (usage recording is the
  one sanctioned module-level accumulator, same as TS).

## Suggested build order (each step leaves the repo green)

1. Scaffold: uv init, pyproject (deps, scripts, ruff/pyright config),
   .gitignore, .env.example, copy fixtures, empty package. Checks pass.
2. models.py + config.py + fixture-loading + test_fixtures.py.
3. render.py + test_render.py (golden strings from TS — pure, no model).
4. metrics.py + usage.py + their tests (still no model).
5. llm.py (call_tool + corrective retry + embed + verbose + usage recording).
6. generate.py + verify.py + pipeline.py + cli.py -> `uv run cited-summary`
   and --tamper work end-to-end against Ollama.
7. retrieve.py + test_retrieve.py + --rag wiring.
8. eval_run.py over the labeled set.
9. mcp_server.py + test_mcp.py.
10. README.md, final check + full test pass.
