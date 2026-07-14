"""Hackathon page scraper using crawl4ai.

This module handles the raw HTML fetching and text extraction layer.
It targets both the /rules page and the main hackathon page, then
cleans the HTML into usable text via BeautifulSoup.

Uses the same crawl4ai + BeautifulSoup pattern already established in
src/planner/rules.py and src/assistant/ingestion.py.
"""

from __future__ import annotations

import asyncio
import logging
import re
from dataclasses import dataclass, field
from typing import List

from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)


@dataclass
class ScrapeResult:
    """Raw text extracted from one or more hackathon pages."""

    text: str = ""
    source_urls: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


def _normalize_url(url: str) -> str:
    """Strip whitespace and trailing slash from URL."""
    return (url or "").strip().rstrip("/")


def _extract_text_from_html(html: str) -> str:
    """Extract clean text from HTML using BeautifulSoup.

    Follows the same pattern as src/planner/rules.py::_extract_text.
    """
    if not html:
        return ""

    soup = BeautifulSoup(html, "html.parser")

    # Remove non-content elements
    for tag in soup(["script", "style", "noscript", "nav", "footer", "header"]):
        tag.decompose()

    # Prefer main content containers
    container = (
        soup.select_one("#content")
        or soup.select_one("#main")
        or soup.select_one("main")
        or soup.select_one("article")
        or soup.body
        or soup
    )

    text = container.get_text(separator="\n", strip=True)
    # Collapse excessive newlines
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text


async def _crawl_page(url: str, timeout_ms: int = 30000) -> str:
    """Crawl a single page using crawl4ai and return extracted text.

    Returns empty string on failure (does not raise).
    """
    try:
        from crawl4ai import AsyncWebCrawler
    except ImportError:
        logger.warning("crawl4ai is not installed; scraping will be unavailable.")
        return ""

    try:
        async with AsyncWebCrawler(verbose=False) as crawler:
            result = await crawler.arun(
                url=url,
                js=True,
                wait_for="body",
                timeout=timeout_ms,
            )

        if not getattr(result, "success", False):
            error_msg = getattr(result, "error_message", "unknown error")
            logger.warning("Crawl failed for %s: %s", url, error_msg)
            return ""

        html = (
            getattr(result, "html", "")
            or getattr(result, "cleaned_html", "")
            or ""
        )
        return _extract_text_from_html(html)

    except Exception as exc:
        logger.warning("Exception crawling %s: %s", url, exc)
        return ""


def _run_async(coro):
    """Run an async coroutine from sync context.

    Handles the case where an event loop is already running
    (e.g., inside Jupyter or FastAPI).
    """
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    if loop and loop.is_running():
        # If we're already in an async context, create a new thread
        import concurrent.futures

        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(asyncio.run, coro)
            return future.result(timeout=60)
    else:
        return asyncio.run(coro)


def scrape_hackathon_pages(url: str) -> ScrapeResult:
    """Scrape hackathon rules and main page, returning combined clean text.

    This is the primary entry point for the scraper layer. It attempts
    to scrape both {url}/rules and {url}, combining the results.

    Args:
        url: The base hackathon URL (e.g., "https://devpost.com/hackathons/my-hack").

    Returns:
        ScrapeResult with combined text from all successfully scraped pages.
    """
    normalized_url = _normalize_url(url)
    if not normalized_url:
        return ScrapeResult(
            warnings=["No hackathon URL provided. Cannot scrape."]
        )

    result = ScrapeResult()
    rules_url = f"{normalized_url}/rules"

    async def _scrape_all():
        texts = []
        urls_scraped = []
        warnings = []

        # 1. Attempt /rules page (highest priority)
        rules_text = await _crawl_page(rules_url)
        if rules_text and len(rules_text) > 50:
            texts.append(f"=== RULES PAGE ({rules_url}) ===\n{rules_text}")
            urls_scraped.append(rules_url)
        else:
            warnings.append(
                f"Rules page ({rules_url}) returned insufficient content. "
                "Falling back to main page."
            )

        # 2. Attempt main page
        main_text = await _crawl_page(normalized_url)
        if main_text and len(main_text) > 50:
            texts.append(f"=== MAIN PAGE ({normalized_url}) ===\n{main_text}")
            urls_scraped.append(normalized_url)
        else:
            warnings.append(
                f"Main page ({normalized_url}) returned insufficient content."
            )

        return "\n\n".join(texts), urls_scraped, warnings

    try:
        text, source_urls, warnings = _run_async(_scrape_all())
        result.text = text
        result.source_urls = source_urls
        result.warnings = warnings
    except Exception as exc:
        result.warnings.append(f"Complete scrape failure: {exc}")

    if not result.text.strip():
        result.warnings.append(
            "No usable text was scraped from any page. "
            "The context engine will operate in degraded mode."
        )

    return result


__all__ = ["scrape_hackathon_pages", "ScrapeResult"]
