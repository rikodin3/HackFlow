"""Scrape metrics collector and health monitoring system."""

import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import List, Dict

logger = logging.getLogger(__name__)


@dataclass
class ScrapeMetrics:
    platform: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    pages_fetched: int = 0
    items_found: int = 0
    items_parsed: int = 0
    items_failed: int = 0
    missing_fields: Dict[str, int] = field(default_factory=dict)
    response_times: List[float] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)

    def log_report(self):
        avg_rt = sum(self.response_times) / len(self.response_times) if self.response_times else 0.0
        logger.info(f"=== Scrape Metrics for {self.platform} ===")
        logger.info(f"Fetched at: {self.timestamp.isoformat()}")
        logger.info(f"Pages fetched: {self.pages_fetched}")
        logger.info(f"Items found: {self.items_found}")
        logger.info(f"Items parsed successfully: {self.items_parsed}")
        logger.info(f"Items failed: {self.items_failed}")
        logger.info(f"Avg Response Time: {avg_rt:.2f}s")
        if self.missing_fields:
            logger.info(f"Missing expected fields: {self.missing_fields}")
        if self.errors:
            logger.warning(f"Errors occurred during scrape: {self.errors}")
        
        # Check alerts based on items that actually failed to parse due to exceptions
        total_processed = self.items_parsed + self.items_failed
        if total_processed > 0 and (self.items_failed / total_processed) > 0.2:
            logger.critical(f"ALERT: Parsing failure rate exceeds 20% for {self.platform}!")
        if self.items_found > 0 and self.items_parsed == 0:
            logger.critical(f"ALERT: 0 results parsed for {self.platform}!")
