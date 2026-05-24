import logging
import re
from dataclasses import dataclass
from typing import List

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger("HackathonAssistant.WebSearch")


@dataclass
class WebSearchResult:
    title: str
    url: str
    snippet: str = ""


class WebSearchClient:
    def __init__(
        self,
        user_agent: str = (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/122.0.0.0 Safari/537.36"
        ),
    ) -> None:
        self.user_agent = user_agent

    def _build_soup(self, html: str) -> BeautifulSoup:
        try:
            return BeautifulSoup(html, "lxml")
        except Exception:
            return BeautifulSoup(html, "html.parser")

    def search(self, query: str, max_results: int = 5) -> List[WebSearchResult]:
        """Search using Yahoo Search. Returns empty list if search fails."""
        if not query or max_results <= 0:
            return []

        try:
            response = requests.get(
                "https://search.yahoo.com/search",
                params={"p": query},
                headers={"User-Agent": self.user_agent},
                timeout=12,
            )
            response.raise_for_status()
            
            if response.status_code != 200:
                logger.warning("Yahoo search returned status code %s", response.status_code)
                return []
            
            soup = self._build_soup(response.text)
            results = []
            
            for idx, result in enumerate(soup.select(".algo")):
                if idx >= max_results:
                    break
                
                title_elem = result.select_one(".compTitle a")
                if not title_elem:
                    continue
                
                # Extract title from h3 or fallback to link text
                title = ""
                h3 = title_elem.select_one("h3.title")
                if h3:
                    title = h3.get_text(" ", strip=True)
                else:
                    title = title_elem.get_text(" ", strip=True)
                
                url = title_elem.get("href", "").strip()
                if not url:
                    continue
                
                # Extract snippet
                snippet = ""
                snippet_elem = result.select_one(".compTitle ~ div, .compText, .fz-ms")
                if snippet_elem:
                    snippet = snippet_elem.get_text(" ", strip=True)
                
                results.append(WebSearchResult(title=title, url=url, snippet=snippet))
            
            if not results:
                logger.warning("No results found for query: %s", query)
            
            return results
        
        except requests.exceptions.RequestException as exc:
            logger.error("Yahoo search request failed: %s", exc)
            return []
        except Exception as exc:
            logger.error("Yahoo search parsing failed: %s", exc)
            return []

    def fetch_page_text(self, url: str, max_chars: int = 4000) -> str:
        """Fetch and extract text content from a webpage."""
        if not url:
            return ""

        try:
            response = requests.get(
                url,
                headers={
                    "User-Agent": self.user_agent,
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                    "Accept-Language": "en-US,en;q=0.9",
                },
                timeout=12,
            )
            response.raise_for_status()
        except Exception as exc:
            logger.warning("Web page fetch failed for %s: %s", url, exc)
            return ""

        soup = self._build_soup(response.text)
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()

        text = soup.get_text(" ", strip=True)
        text = re.sub(r"\s+", " ", text)

        if max_chars and len(text) > max_chars:
            text = text[:max_chars]

        return text
