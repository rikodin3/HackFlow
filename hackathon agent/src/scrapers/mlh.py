"""Stub scraper for Major League Hacking (MLH)."""

from typing import List
from src.schemas import Hackathon
from src.scrapers.base import BaseScraper


class MlhScraper(BaseScraper):
    """Stub scraper for MLH (to be implemented with official API)."""

    def fetch(self) -> List[Hackathon]:
        """
        Placeholder implementation.
        MLH requires an API token for OAuth access. 
        """
        # In a real scenario, this would hit https://mlh.io/seasons/2025/events
        return []