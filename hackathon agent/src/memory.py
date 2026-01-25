"""Persistent storage layer for the agent."""

import json
import logging
from pathlib import Path
from typing import List, Optional
from src.schemas import Hackathon

logger = logging.getLogger(__name__)

DEFAULT_MEMORY_PATH = Path("data/memory.json")


class Memory:
    """Handles persistence and deduplication of hackathons."""

    def __init__(self, file_path: Path = DEFAULT_MEMORY_PATH):
        self.file_path = file_path
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        self._seen_urls: set[str] = set()
        self._ensure_storage_exists()

    def _ensure_storage_exists(self):
        """Create file if not exists."""
        if not self.file_path.exists():
            self._save_data([])

    def _load_data(self) -> List[dict]:
        """Load raw JSON data."""
        try:
            with open(self.file_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except json.JSONDecodeError:
            logger.warning("Memory file corrupted, resetting.")
            return []

    def _save_data(self, data: List[dict]):
        """Write raw JSON data."""
        with open(self.file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def load_all(self) -> List[Hackathon]:
        """Load all known hackathons into memory and update set."""
        raw_data = self._load_data()
        self._seen_urls = {item["url"] for item in raw_data}
        return [Hackathon(**item) for item in raw_data]

    def is_known(self, url: str) -> bool:
        """Check if hackathon URL is already in memory."""
        return url in self._seen_urls

    def add(self, hackathon: Hackathon):
        """Add a new hackathon to storage."""
        if hackathon.url in self._seen_urls:
            return

        current_data = self._load_data()
        current_data.append(hackathon.model_dump())
        
        self._save_data(current_data)
        self._seen_urls.add(str(hackathon.url))
        logger.debug(f"Stored new hackathon: {hackathon.name}")

    def update_score(self, url: str, new_score: float):
        """Update score of an existing hackathon."""
        current_data = self._load_data()
        updated = False
        for item in current_data:
            if item["url"] == url:
                item["relevance_score"] = new_score
                updated = True
                break
        
        if updated:
            self._save_data(current_data)