"""Eval metrics for the verifier.

Positive class = "unsupported": the guardrail exists to CATCH bad citations, so
recall here is "what fraction of bad citations did we catch" and precision is
"when we cry wolf, how often is it really a wolf". Accuracy alone would hide a
verifier that rubber-stamps.
"""

from dataclasses import dataclass

from .models import Verdict


@dataclass(frozen=True)
class Confusion:
    tp: int  # expected unsupported, predicted unsupported (caught)
    fp: int  # expected supported, predicted unsupported (false alarm)
    fn: int  # expected unsupported, predicted supported (missed — the bad one)
    tn: int  # expected supported, predicted supported


def confusion(expected: list[Verdict], predicted: list[Verdict]) -> Confusion:
    if len(expected) != len(predicted):
        raise ValueError(
            f"confusion: length mismatch ({len(expected)} vs {len(predicted)})"
        )
    tp = fp = fn = tn = 0
    for exp, pred in zip(expected, predicted, strict=True):
        if exp == "unsupported":
            if pred == "unsupported":
                tp += 1
            else:
                fn += 1
        else:
            if pred == "unsupported":
                fp += 1
            else:
                tn += 1
    return Confusion(tp=tp, fp=fp, fn=fn, tn=tn)


def _ratio(num: float, denom: float) -> float:
    return 0.0 if denom == 0 else num / denom


def precision(c: Confusion) -> float:
    return _ratio(c.tp, c.tp + c.fp)


def recall(c: Confusion) -> float:
    return _ratio(c.tp, c.tp + c.fn)


def f1(c: Confusion) -> float:
    p = precision(c)
    r = recall(c)
    return _ratio(2 * p * r, p + r)


def accuracy(c: Confusion) -> float:
    return _ratio(c.tp + c.tn, c.tp + c.fp + c.fn + c.tn)


def format_metrics(c: Confusion) -> str:
    def pct(n: float) -> str:
        return f"{n * 100:.1f}%"

    return "\n".join(
        [
            "confusion (positive = unsupported):",
            f"  caught bad citations (tp): {c.tp}",
            f"  false alarms        (fp): {c.fp}",
            f"  missed bad citations(fn): {c.fn}",
            f"  correct passes      (tn): {c.tn}",
            f"precision: {pct(precision(c))}  recall: {pct(recall(c))}  "
            f"f1: {pct(f1(c))}  accuracy: {pct(accuracy(c))}",
        ]
    )
