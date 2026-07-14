"""Shared configuration and paths."""

from dataclasses import dataclass
from pathlib import Path
import os

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
ASSISTANT_INDEX_DIR = DATA_DIR / "vector_stores" / "faiss_index"

# Zero-dependency .env loader to support local development configurations
env_path = PROJECT_ROOT / ".env"
if env_path.exists():
    with open(env_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                key, val = line.split("=", 1)
                key = key.strip()
                val = val.strip().strip("'\"")
                if key and (key not in os.environ or os.environ[key] == ""):
                    os.environ[key] = val


@dataclass(frozen=True)
class Settings:
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
    POSTGRES_URL: str = os.getenv("POSTGRES_URL", "")

    MODEL_HEAVYWEIGHT: str = "qwen/qwen3-32b"
    MODEL_LIGHTWEIGHT: str = "llama-3.1-8b-instant"

    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"

    RANKING_TFIDF_WEIGHT: float = 0.25
    RANKING_EMBEDDING_WEIGHT: float = 0.25
    RANKING_PRIZE_WEIGHT: float = 0.15
    RANKING_POPULARITY_WEIGHT: float = 0.10
    RANKING_URGENCY_WEIGHT: float = 0.15
    RANKING_COMPETITION_WEIGHT: float = 0.10

    RANKER_TOP_N: int = 10
    SELECTION_TOP_K: int = 5

    SCRAPE_CACHE_TTL_HOURS: int = 6
    MEMORY_RETENTION_DAYS: int = 60

    # FAISS pickle loading executes untrusted pickle data; require an explicit opt-in.
    ALLOW_DANGEROUS_DESERIALIZATION: bool = os.getenv(
        "ALLOW_DANGEROUS_DESERIALIZATION", "false"
    ).strip().lower() in {"1", "true", "yes", "on"}

    INDEX_DIR: str = str(ASSISTANT_INDEX_DIR)
