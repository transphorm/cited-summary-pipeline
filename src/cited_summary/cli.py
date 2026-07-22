"""CLI entry point. argparse is enough — no framework.

stdout discipline: --json output is the ONLY thing on stdout; stats, verbose, and
retrieval ranking all go to stderr, so `--json` stays machine-parseable.
"""

import argparse
import json
import sys

from .config import CONFIG
from .fixtures import load_sources
from .generate import generate
from .llm import set_verbose
from .models import Source, Summary, Verification
from .pipeline import pipeline
from .render import render
from .retrieve import retrieve
from .usage import format_usage, get_usage
from .verify import verify

_DEFAULT_RAG_QUERY = "this person's professional background and volunteer work"


def _wrong_id_for(source_ids: list[int], all_sources: list[Source]) -> int:
    """Pick a source id NOT already cited by the claim, so the tampered citation
    is guaranteed wrong.
    """
    bad = next((s for s in all_sources if s.id not in source_ids), None)
    return bad.id if bad is not None else all_sources[0].id


def _load_rag_sources(query: str) -> list[Source]:
    """--rag: retrieve top-k from the larger corpus instead of stuffing everything
    into context. The pipeline downstream is unchanged.
    """
    corpus = load_sources("sources.rag.json")
    ranked = retrieve(query, corpus, CONFIG.retrieval_k)
    print(
        f'[rag] query "{query}" over {len(corpus)} sources, kept top {len(ranked)}:',
        file=sys.stderr,
    )
    for r in ranked:
        print(
            f"[rag]   {r.score:.3f} [{r.source.id}] {r.source.label}", file=sys.stderr
        )
    return [r.source for r in ranked]


def _dump(summary: Summary, verifications: list[Verification]) -> str:
    # Python-produced JSON is snake_case (deviation #3): by_alias defaults to False.
    return json.dumps(
        {
            "summary": summary.model_dump(),
            "verifications": [v.model_dump() for v in verifications],
        },
        indent=2,
    )


def main() -> None:
    parser = argparse.ArgumentParser(prog="cited-summary")
    parser.add_argument("--json", action="store_true", dest="json_only")
    parser.add_argument("--tamper", action="store_true")
    parser.add_argument("--stats", action="store_true")
    parser.add_argument("--verbose", action="store_true")
    # nargs="?" gives an optional query: `--rag` alone uses the default, `--rag q`
    # uses q, and `--rag --tamper` leaves --tamper for its own flag.
    parser.add_argument(
        "--rag", nargs="?", const=_DEFAULT_RAG_QUERY, default=None, metavar="query"
    )
    args = parser.parse_args()

    set_verbose(args.verbose)

    sources = (
        _load_rag_sources(args.rag)
        if args.rag is not None
        else load_sources("sources.example.json")
    )

    if args.tamper:
        # Prove the guardrail: corrupt one claim's citation to a wrong id, then
        # re-verify and show the verifier flagging it UNSUPPORTED.
        summary = generate(sources)
        if summary.claims:
            target = summary.claims[0]
            before = list(target.source_ids)
            target.source_ids = [_wrong_id_for(before, sources)]
            print(
                f"[--tamper] claim 0 citation {before} -> {target.source_ids}",
                file=sys.stderr,
            )
        verifications = verify(sources, summary)
        # Force "flag" here: the whole point of --tamper is to SEE the catch.
        rendered = render(sources, summary, verifications, "flag")
    else:
        result = pipeline(sources)
        summary = result.summary
        verifications = result.verifications
        rendered = result.rendered

    if args.json_only:
        print(_dump(summary, verifications))
    else:
        print(rendered)
        print("\n--- raw ---")
        print(_dump(summary, verifications))

    # stderr so --json stdout stays machine-parseable.
    if args.stats:
        print(f"\n--- tokens ---\n{format_usage(get_usage())}", file=sys.stderr)


if __name__ == "__main__":
    main()
