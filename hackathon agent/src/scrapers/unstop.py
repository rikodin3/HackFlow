"""Stub scraper for Unstop (formerly Dare2Compete)."""

from typing import List
from src.schemas import Hackathon
from src.scrapers.base import BaseScraper


class UnstopScraper(BaseScraper):
    """Stub scraper for Unstop."""

    def fetch(self) -> List[Hackathon]:
        """
        Placeholder implementation.
        """
        return []