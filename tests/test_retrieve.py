"""Pure math half of retrieval — no embedding model involved."""

import math

import pytest

from cited_summary.models import Source
from cited_summary.retrieve import cosine_similarity, rank_by_similarity


def test_cosine_similarity():
    assert cosine_similarity([1, 0], [1, 0]) == 1  # identical -> 1
    assert cosine_similarity([1, 0], [0, 1]) == 0  # orthogonal -> 0
    assert cosine_similarity([1, 0], [-1, 0]) == -1  # opposite -> -1
    assert cosine_similarity([0, 0], [1, 1]) == 0  # zero vector -> 0

    # Scale-invariant: cosine measures direction, not magnitude.
    assert abs(cosine_similarity([3, 4], [30, 40]) - 1) < 1e-9

    # Hand-computed: [1,2,3]·[4,5,6]=32, |a|=√14, |b|=√77 -> 32/√1078
    expected = 32 / math.sqrt(14 * 77)
    assert abs(cosine_similarity([1, 2, 3], [4, 5, 6]) - expected) < 1e-9

    with pytest.raises(ValueError, match="dimension mismatch"):
        cosine_similarity([1, 2], [1, 2, 3])
    with pytest.raises(ValueError, match="dimension mismatch"):
        cosine_similarity([], [])


def _src(id: int) -> Source:
    return Source(id=id, label=f"S{id}", text=f"text {id}")


def test_rank_by_similarity():
    sources = [_src(1), _src(2), _src(3)]
    query = [1.0, 0.0]
    vecs = [
        [0.0, 1.0],  # orthogonal -> 0
        [1.0, 0.0],  # identical -> 1
        [1.0, 1.0],  # 45° -> ~0.707
    ]

    ranked = rank_by_similarity(query, sources, vecs)
    assert [r.source.id for r in ranked] == [2, 3, 1]  # descending similarity
    assert ranked[0].score == 1
    assert ranked[2].score == 0

    with pytest.raises(ValueError, match="one vector required per source"):
        rank_by_similarity(query, sources, vecs[:2])
