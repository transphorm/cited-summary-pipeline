"""Minimal RAG: embed query + sources, rank by cosine similarity, keep top k.

In-memory and brute-force on purpose — a vector DB is an optimization for corpus
size, not a different algorithm. The math below IS the retrieval, so it stays
pure (stdlib `math`, no numpy — the corpus is tiny) and testable, split from the
embedding call.
"""

import math
from dataclasses import dataclass

from .llm import embed
from .models import Source


@dataclass(frozen=True)
class Ranked:
    source: Source
    score: float


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if len(a) != len(b) or len(a) == 0:
        raise ValueError(
            f"cosine_similarity: dimension mismatch ({len(a)} vs {len(b)})"
        )
    dot = 0.0
    norm_a = 0.0
    norm_b = 0.0
    for x, y in zip(a, b, strict=True):
        dot += x * y
        norm_a += x * x
        norm_b += y * y
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (math.sqrt(norm_a) * math.sqrt(norm_b))


def rank_by_similarity(
    query_vec: list[float],
    sources: list[Source],
    source_vecs: list[list[float]],
) -> list[Ranked]:
    if len(sources) != len(source_vecs):
        raise ValueError("rank_by_similarity: one vector required per source")
    ranked = [
        Ranked(source=source, score=cosine_similarity(query_vec, vec))
        for source, vec in zip(sources, source_vecs, strict=True)
    ]
    ranked.sort(key=lambda r: r.score, reverse=True)
    return ranked


def retrieve(query: str, sources: list[Source], k: int) -> list[Ranked]:
    # nomic-embed-text is trained with task prefixes; asymmetric search wants
    # search_query on one side and search_document on the other.
    vectors = embed(
        [f"search_query: {query}"] + [f"search_document: {s.text}" for s in sources]
    )
    if len(vectors) == 0:
        raise ValueError("retrieve: embedding call returned no vectors")
    query_vec, *source_vecs = vectors
    return rank_by_similarity(query_vec, sources, source_vecs)[:k]
