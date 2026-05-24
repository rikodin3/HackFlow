"""Shared configuration and paths."""

from dataclasses import dataclass
from pathlib import Path
import os

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
ASSISTANT_INDEX_DIR = DATA_DIR / "vector_stores" / "faiss_index"


@dataclass(frozen=True)
class Settings:
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
    POSTGRES_URL: str = os.getenv("POSTGRES_URL", "")

    MODEL_HEAVYWEIGHT: str = "qwen/qwen3-32b"
    MODEL_LIGHTWEIGHT: str = "llama-3.1-8b-instant"

    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"

    RANKING_TFIDF_WEIGHT: float = 0.3
    RANKING_EMBEDDING_WEIGHT: float = 0.3
    RANKING_PRIZE_WEIGHT: float = 0.2
    RANKING_POPULARITY_WEIGHT: float = 0.2

    SCRAPE_CACHE_TTL_HOURS: int = 6
    MEMORY_RETENTION_DAYS: int = 60

    ALLOW_DANGEROUS_DESERIALIZATION: bool = True

    INDEX_DIR: str = str(ASSISTANT_INDEX_DIR)
