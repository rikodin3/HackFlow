"""Scraper package exports and dynamic registry."""

from typing import List, Dict, Type
from src.scrapers.base import BaseScraper
from src.scrapers.devpost import DevpostScraper
from src.scrapers.mlh import MlhScraper
from src.scrapers.unstop import UnstopScraper

SCRAPER_REGISTRY: Dict[str, Type[BaseScraper]] = {
    "devpost": DevpostScraper,
    "mlh": MlhScraper,
    "unstop": UnstopScraper,
}


def get_scraper(platform: str) -> BaseScraper:
    cls = SCRAPER_REGISTRY.get(platform.lower())
    if not cls:
        raise ValueError(f"Unknown scraper platform: {platform}")
    return cls()


def get_all_scrapers() -> List[BaseScraper]:
    return [cls() for cls in SCRAPER_REGISTRY.values()]


__all__ = [
    "BaseScraper",
    "DevpostScraper",
    "MlhScraper",
    "UnstopScraper",
    "SCRAPER_REGISTRY",
    "get_scraper",
    "get_all_scrapers",
]