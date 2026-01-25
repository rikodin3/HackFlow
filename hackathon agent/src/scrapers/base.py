"""Abstract base class for scrapers."""

from abc import ABC, abstractmethod
from typing import List
from src.schemas import Hackathon


class BaseScraper(ABC):
    """Abstract interface that all scrapers must implement."""

    def __init__(self):
        self.platform_name = self.__class__.__name__.lower().replace("scraper", "")

    @abstractmethod
    def fetch(self) -> List[Hackathon]:
        """
        Discover hackathons from the platform.
        
        Returns:
            List[Hackathon]: A list of normalized hackathon objects.
        """
        pass