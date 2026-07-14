"""Embedding helpers for hackathons (moved into recommendation package)."""

import logging
from functools import lru_cache
from typing import List, Tuple

import numpy as np

try:
    from sentence_transformers import SentenceTransformer
except Exception:
    SentenceTransformer = None

from src.schemas import Hackathon
from src.settings import Settings

logger = logging.getLogger(__name__)
settings = Settings()


def build_hackathon_text(hackathon: Hackathon) -> str:
    parts = [
        hackathon.name,
        hackathon.platform,
        " ".join(hackathon.tags),
        hackathon.description or "",
        hackathon.prize or "",
        hackathon.location or "",
        hackathon.location_mode or "",
        hackathon.status or "",
        f"{hackathon.duration_days} days" if hackathon.duration_days else "",
        hackathon.organizer_name or "",
        hackathon.start_date or "",
        hackathon.submission_deadline or "",
    ]
    return " ".join(p for p in parts if p).strip()


@lru_cache(maxsize=1)
def _load_embedding_model(model_name: str):
    if SentenceTransformer is None:
        raise ImportError("sentence-transformers is not installed")
    return SentenceTransformer(model_name)


def embed_texts(texts: List[str]) -> Tuple[List[List[float]], bool]:
    if not texts:
        return [], False

    if SentenceTransformer is None:
        logger.warning("sentence-transformers not installed; embeddings disabled.")
        return [], False

    try:
        model = _load_embedding_model(settings.EMBEDDING_MODEL)
        vectors = model.encode(
            texts,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        vectors = np.asarray(vectors)
        return [v.astype(float).tolist() for v in vectors], True
    except Exception as exc:
        logger.warning(f"Embedding generation failed: {exc}")
        return [], False
