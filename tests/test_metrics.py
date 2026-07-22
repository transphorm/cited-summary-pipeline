"""Pure precision/recall/f1 over verdicts — ported from the TS golden tests."""

from cited_summary.metrics import (
    Confusion,
    accuracy,
    confusion,
    f1,
    format_metrics,
    precision,
    recall,
)
from cited_summary.models import Verdict

U: Verdict = "unsupported"
S: Verdict = "supported"


def test_confusion():
    # expected:  U U U S S S
    # predicted: U S U U S S  -> tp=2 fn=1 fp=1 tn=2
    c = confusion([U, U, U, S, S, S], [U, S, U, U, S, S])
    assert c == Confusion(tp=2, fp=1, fn=1, tn=2)

    import pytest

    with pytest.raises(ValueError, match="length mismatch"):
        confusion([U], [U, S])


def test_metrics():
    c = Confusion(tp=2, fp=1, fn=1, tn=2)
    assert precision(c) == 2 / 3
    assert recall(c) == 2 / 3
    assert abs(f1(c) - 2 / 3) < 1e-9  # f1 of equal p/r equals both
    assert accuracy(c) == 4 / 6

    # Perfect verifier.
    perfect = Confusion(tp=5, fp=0, fn=0, tn=5)
    assert precision(perfect) == 1
    assert recall(perfect) == 1
    assert f1(perfect) == 1
    assert accuracy(perfect) == 1

    # Rubber-stamper: says "supported" to everything. Accuracy looks half-decent,
    # recall exposes it — this asymmetry is why the eval reports both.
    stamp = confusion([U, U, U, S, S], [S, S, S, S, S])
    assert recall(stamp) == 0
    assert accuracy(stamp) == 2 / 5

    # Zero denominators must not produce NaN.
    empty = Confusion(tp=0, fp=0, fn=0, tn=0)
    assert precision(empty) == 0
    assert recall(empty) == 0
    assert f1(empty) == 0
    assert accuracy(empty) == 0


def test_format_metrics():
    out = format_metrics(Confusion(tp=2, fp=1, fn=1, tn=2))
    assert "precision: 66.7%" in out
    assert "recall: 66.7%" in out
    assert "(tp): 2" in out
