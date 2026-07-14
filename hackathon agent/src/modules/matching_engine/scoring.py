"""Recency, vector, and deterministic matching score helpers."""

from __future__ import annotations

import hashlib
import math
import re
from datetime import datetime, timezone
from typing import Iterable, List, Sequence, Set

VECTOR_DIMENSIONS = 384


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def recency_weight(observed_at: datetime | None, now: datetime | None = None) -> float:
    if observed_at is None:
        return 0.65
    now = now or utc_now()
    if observed_at.tzinfo is None:
        observed_at = observed_at.replace(tzinfo=timezone.utc)
    age_days = max((now - observed_at).days, 0)
    if age_days <= 90:
        return 1.25
    if age_days <= 183:
        return 1.10
    if age_days <= 365:
        return 1.00
    if age_days <= 730:
        return 0.65
    if age_days <= 1095:
        return 0.35
    return 0.15


def source_weight(source_type: str) -> float:
    weights = {
        "AUTHORED_PR": 1.00,
        "SOLE_OWNER_MANIFEST": 0.90,
        "SOLE_OWNER_README": 0.75,
        "REPOSITORY_TOPIC": 0.45,
        "NON_CODE_EVIDENCE": 0.85,
        "SELF_DECLARED": 0.35,
    }
    return weights.get(source_type, 0.5)


def tokenize(text: str) -> Set[str]:
    return {t for t in re.split(r"[^a-z0-9+#.]+", (text or "").lower()) if len(t) > 1}


def cosine_similarity(a: Sequence[float] | None, b: Sequence[float] | None) -> float:
    if not a or not b:
        return 0.0
    limit = min(len(a), len(b))
    dot = sum(float(a[i]) * float(b[i]) for i in range(limit))
    norm_a = math.sqrt(sum(float(x) * float(x) for x in a[:limit]))
    norm_b = math.sqrt(sum(float(x) * float(x) for x in b[:limit]))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return max(0.0, min(dot / (norm_a * norm_b), 1.0))


def lexical_similarity(a: str, b: str) -> float:
    left = tokenize(a)
    right = tokenize(b)
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def _hash_embedding(text: str) -> List[float]:
    vector = [0.0] * VECTOR_DIMENSIONS
    tokens = sorted(tokenize(text))
    for token in tokens:
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        for idx, byte in enumerate(digest):
            bucket = (byte + idx * 31) % VECTOR_DIMENSIONS
            vector[bucket] += 1.0 if byte % 2 == 0 else -1.0
    norm = math.sqrt(sum(v * v for v in vector))
    if norm == 0.0:
        return vector
    return [round(v / norm, 8) for v in vector]


def embed_with_fallback(texts: Iterable[str]) -> List[List[float]]:
    text_list = [text or "" for text in texts]
    try:
        from src.recommendation.embeddings import embed_texts

        vectors, ok = embed_texts(text_list)
        if ok and len(vectors) == len(text_list):
            return vectors
    except Exception:
        pass
    return [_hash_embedding(text) for text in text_list]


def blended_similarity(
    query_text: str,
    candidate_text: str,
    query_vector: Sequence[float] | None = None,
    candidate_vector: Sequence[float] | None = None,
) -> float:
    vector_score = cosine_similarity(query_vector, candidate_vector)
    lexical_score = lexical_similarity(query_text, candidate_text)
    if vector_score == 0.0:
        return round(lexical_score, 4)
    return round((vector_score * 0.82) + (lexical_score * 0.18), 4)


def taxonomy_overlap_multiplier(query_terms: Iterable[str], candidate_terms: Iterable[str]) -> float:
    query = {t.lower() for t in query_terms if t}
    candidate = {t.lower() for t in candidate_terms if t}
    if not query or not candidate:
        return 1.0
    overlap = len(query & candidate) / len(query)
    if overlap >= 0.75:
        return 1.2
    if overlap >= 0.4:
        return 1.08
    if overlap == 0:
        return 0.85
    return 1.0


def clamp_score(score: float) -> float:
    return round(max(0.0, min(score, 1.0)), 4)
