"""Eval harness: run the verifier over a hand-labeled claim set and report
precision/recall. This is the answer to "how do you know the guardrail works" —
a number, not a demo. Renamed from eval.ts because `eval` is a Python builtin.
"""

import sys

from pydantic import BaseModel, TypeAdapter

from .fixtures import load_sources, read_fixture
from .metrics import confusion, format_metrics
from .models import Claim, Source, Summary, Verdict
from .usage import format_usage, get_usage
from .verify import verify


class LabeledExample(BaseModel):
    claim: Claim
    expected: Verdict
    # direct | paraphrase | multi-source | wrong-source | fabricated | distortion
    category: str


_labeled_adapter = TypeAdapter(list[LabeledExample])


def load_labeled() -> list[LabeledExample]:
    return _labeled_adapter.validate_json(read_fixture("eval.labeled.json"))


# Small batches: 30+ claims in one prompt degrades a small verifier model and a
# single malformed response would sink the whole run.
BATCH_SIZE = 6


def _predict_all(labeled: list[LabeledExample], sources: list[Source]) -> list[Verdict]:
    predicted: list[Verdict] = []
    for start in range(0, len(labeled), BATCH_SIZE):
        batch = labeled[start : start + BATCH_SIZE]
        summary = Summary(claims=[example.claim for example in batch])
        verifications = verify(sources, summary)
        for local in range(len(batch)):
            v = next((r for r in verifications if r.claim_index == local), None)
            # Fail closed: a claim the verifier never ruled on is not trusted.
            predicted.append(v.verdict if v is not None else "unsupported")
        done = min(start + BATCH_SIZE, len(labeled))
        print(f"[eval] {done}/{len(labeled)} claims verified", file=sys.stderr)
    return predicted


def main() -> None:
    sources = load_sources("sources.example.json")
    labeled = load_labeled()

    expected: list[Verdict] = [example.expected for example in labeled]
    predicted = _predict_all(labeled, sources)

    misses = [
        (i, example, pred)
        for i, (example, pred) in enumerate(zip(labeled, predicted, strict=True))
        if pred != example.expected
    ]

    print(f"\n=== eval: {len(labeled)} labeled claims ===\n")
    if len(misses) == 0:
        print("no mispredictions")
    else:
        print("mispredictions:")
        for i, example, pred in misses:
            print(
                f'  #{i} [{example.category}] "{example.claim.text}" '
                f"cites {example.claim.source_ids} — "
                f"expected {example.expected}, got {pred}"
            )

    print(f"\n{format_metrics(confusion(expected, predicted))}")
    print(f"\n--- tokens ---\n{format_usage(get_usage())}")


if __name__ == "__main__":
    main()
