"""Lightweight scrape cache metadata."""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from src.settings import DATA_DIR

CACHE_META_PATH = DATA_DIR / "cache_meta.json"


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_iso(dt_str: str) -> Optional[datetime]:
    try:
        return datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
    except ValueError:
        return None


class ScrapeCache:
    """Tracks last fetch timestamps to avoid refetching too often."""

    def __init__(self, file_path: Path = CACHE_META_PATH):
        self.file_path = file_path
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.file_path.exists():
            self._save({})

    def _load(self) -> dict:
        try:
            with open(self.file_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except json.JSONDecodeError:
            return {}

    def _save(self, data: dict) -> None:
        with open(self.file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    def get_last_fetch(self, key: str) -> Optional[datetime]:
        data = self._load()
        value = data.get(key)
        if not value:
            return None
        return _parse_iso(value)

    def set_last_fetch(self, key: str, when: Optional[datetime] = None) -> None:
        data = self._load()
        ts = when or _utc_now()
        data[key] = ts.isoformat()
        self._save(data)

    def is_fresh(self, key: str, ttl_hours: int) -> bool:
        last = self.get_last_fetch(key)
        if not last:
            return False
        age = _utc_now() - last
        return age.total_seconds() <= ttl_hours * 3600

    def age_minutes(self, key: str) -> Optional[int]:
        last = self.get_last_fetch(key)
        if not last:
            return None
        age = _utc_now() - last
        return int(age.total_seconds() // 60)
