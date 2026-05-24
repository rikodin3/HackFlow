"""Hackathon rules resolution and scraping."""

from __future__ import annotations

import asyncio
import json
import logging
import re
from dataclasses import dataclass
from typing import Any, Optional

from bs4 import BeautifulSoup

from src.planner.models import HackathonRules, PlannerForm

logger = logging.getLogger(__name__)


def _normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").strip())


def _normalize_url(value: str) -> str:
    return _normalize_text(value).rstrip("/")


def _rules_url(base_url: str) -> str:
    normalized = _normalize_url(base_url)
    if not normalized:
        return ""
    if normalized.endswith("/rules"):
        return normalized
    return f"{normalized}/rules"


def _extract_text(html: str) -> str:
    soup = BeautifulSoup(html or "", "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    container = soup.select_one("#content") or soup.select_one("#main") or soup.body or soup
    text = container.get_text(separator="\n", strip=True)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _extract_json_blob(text: str) -> dict[str, Any] | None:
    cleaned = (text or "").strip()
    if not cleaned:
        return None
    if cleaned.startswith("```"):
        matches = re.findall(r"```(?:json)?\s*(.*?)```", cleaned, flags=re.DOTALL | re.IGNORECASE)
        if matches:
            cleaned = matches[0].strip()
    if cleaned.startswith("{"):
        try:
            payload = json.loads(cleaned)
            return payload if isinstance(payload, dict) else None
        except json.JSONDecodeError:
            return None
    return None


@dataclass
class RulesFetchResult:
    text: str
    source_url: str
    warnings: list[str]


class RulesResolver:
    """Resolve hackathon rules from the hackathon URL, raw text, or a form."""

    def __init__(self, llm: Any | None = None, rules_fetcher: Any | None = None) -> None:
        self.llm = llm
        self.rules_fetcher = rules_fetcher

    def resolve(
        self,
        raw_text: str = "",
        *,
        form: PlannerForm | None = None,
        name: str = "",
        url: str = "",
    ) -> HackathonRules:
        """Resolve and normalize rules text into a HackathonRules model."""

        form_rules = form.hackathon if form is not None else None
        name = name or (form_rules.name if form_rules else "")
        url = url or (form_rules.url if form_rules else "")

        warnings: list[str] = []
        scraped = self.scrape_rules(url) if url else RulesFetchResult("", "", [])
        warnings.extend(scraped.warnings)

        candidate_text = scraped.text or raw_text or (form_rules.rules_text if form_rules else "")
        if not candidate_text and form_rules is not None:
            candidate_text = form_rules.description or ""

        if self.llm is not None:
            parsed = self._resolve_via_llm(candidate_text, name=name, url=url, seed=form_rules)
            if parsed is not None:
                if warnings:
                    existing = list(parsed.warnings) if hasattr(parsed, "warnings") else []
                    parsed = parsed.model_copy(update={"warnings": existing + warnings}) if hasattr(parsed, "model_copy") else parsed
                return parsed

        rules = self._normalize_rules(
            candidate_text,
            name=name,
            url=url,
            seed=form_rules,
        )

        if warnings:
            existing = list(rules.warnings) if hasattr(rules, "warnings") else []
            rules = rules.model_copy(update={"warnings": existing + warnings}) if hasattr(rules, "model_copy") else rules
        return rules

    def scrape_rules(self, url: str) -> RulesFetchResult:
        """Scrape the hackathon /rules endpoint using crawl4ai."""

        rules_url = _rules_url(url)
        if not rules_url:
            return RulesFetchResult(text="", source_url="", warnings=["No hackathon URL provided."])

        if self.rules_fetcher is not None:
            try:
                text = self.rules_fetcher(rules_url)
                return RulesFetchResult(text=_normalize_text(text), source_url=rules_url, warnings=[])
            except Exception as exc:
                logger.warning("Injected rules fetcher failed for %s: %s", rules_url, exc)
                return RulesFetchResult(text="", source_url=rules_url, warnings=[f"Injected rules fetcher failed: {exc}"])

        try:
            from crawl4ai import AsyncWebCrawler
        except Exception as exc:
            logger.warning("crawl4ai unavailable: %s", exc)
            return RulesFetchResult(text="", source_url=rules_url, warnings=[f"crawl4ai unavailable: {exc}"])

        async def _scrape() -> RulesFetchResult:
            async with AsyncWebCrawler(verbose=False) as crawler:
                result = await crawler.arun(
                    url=rules_url,
                    js=True,
                    wait_for="body",
                    timeout=30000,
                )

            if not getattr(result, "success", False):
                return RulesFetchResult(
                    text="",
                    source_url=rules_url,
                    warnings=[f"Rules scrape failed: {getattr(result, 'error_message', 'unknown error')}"]
                )

            html = getattr(result, "html", "") or getattr(result, "cleaned_html", "") or ""
            if not html:
                return RulesFetchResult(text="", source_url=rules_url, warnings=["Rules scrape returned empty HTML."])

            return RulesFetchResult(text=_extract_text(html), source_url=rules_url, warnings=[])

        try:
            return asyncio.run(_scrape())
        except RuntimeError as exc:
            logger.warning("Rules scraping failed for %s: %s", rules_url, exc)
            return RulesFetchResult(text="", source_url=rules_url, warnings=[f"Rules scraping failed: {exc}"])

    def _normalize_rules(
        self,
        text: str,
        *,
        name: str = "",
        url: str = "",
        seed: HackathonRules | None = None,
    ) -> HackathonRules:
        text = _normalize_text(text)
        base = seed.model_dump() if seed is not None else {}

        extracted = _extract_json_blob(text)
        if extracted is not None:
            try:
                model = HackathonRules.model_validate(extracted)
                if name and not model.name:
                    model.name = name
                if url and not model.url:
                    model.url = url
                if text and not model.rules_text:
                    model.rules_text = text
                if text and not model.brief:
                    model.brief = text[:240]
                return model
            except Exception as exc:
                logger.warning("Failed to validate JSON rules payload: %s", exc)

        hours_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:hours?|hrs?|h)\b", text, flags=re.IGNORECASE)
        team_match = re.search(r"team(?:s)?\s*(?:size)?\s*(?:limit|of|up to)?\s*(\d+)", text, flags=re.IGNORECASE)

        base.update(
            {
                "name": name or base.get("name", ""),
                "url": url or base.get("url", ""),
                "brief": text[:240] or base.get("brief", ""),
                "description": text[:240] or base.get("description", ""),
                "rules_text": text or base.get("rules_text", ""),
                "time_limit_hours": float(hours_match.group(1)) if hours_match else float(base.get("time_limit_hours", 0.0)),
                "team_size_limit": int(team_match.group(1)) if team_match else int(base.get("team_size_limit", 0)),
            }
        )

        if not base.get("allowed_tools"):
            allowed_tools = []
            for marker in ("Python", "FastAPI", "React", "Docker", "Postgres", "OpenAI", "Groq"):
                if re.search(rf"\b{re.escape(marker)}\b", text, flags=re.IGNORECASE):
                    allowed_tools.append(marker)
            base["allowed_tools"] = allowed_tools

        if not base.get("constraints"):
            constraints = []
            for marker in ("paid apis", "deployable", "working demo", "mvp", "no paid apis", "no paid API"):
                if re.search(marker, text, flags=re.IGNORECASE):
                    constraints.append(marker)
            base["constraints"] = constraints

        if not base.get("judging_criteria"):
            criteria = []
            for marker in ("impact", "feasibility", "technical", "demo", "innovation", "deployment"):
                if re.search(marker, text, flags=re.IGNORECASE):
                    criteria.append(marker)
            base["judging_criteria"] = criteria

        model = HackathonRules.model_validate(base)
        return model

    def _resolve_via_llm(
        self,
        text: str,
        *,
        name: str = "",
        url: str = "",
        seed: HackathonRules | None = None,
    ) -> HackathonRules | None:
        prompt = (
            "You are a hackathon rules analyzer. Extract the hackathon rules as JSON with keys "
            "brief, time_limit_hours, team_size_limit, allowed_tools, prohibited_tools, constraints, "
            "judging_criteria, description, name, url, and rules_text. Use the provided text only.\n\n"
            f"Name: {name}\n"
            f"URL: {url}\n"
            f"Rules text:\n{text}\n"
        )
        try:
            if hasattr(self.llm, "invoke"):
                response = self.llm.invoke(prompt)
                content = getattr(response, "content", response)
            else:
                content = self.llm(prompt)
            extracted = _extract_json_blob(str(content))
            if extracted is None:
                return None
            if seed is not None:
                merged = seed.model_dump()
                merged.update(extracted)
                extracted = merged
            if name and not extracted.get("name"):
                extracted["name"] = name
            if url and not extracted.get("url"):
                extracted["url"] = url
            if text and not extracted.get("rules_text"):
                extracted["rules_text"] = text
            return HackathonRules.model_validate(extracted)
        except Exception as exc:
            logger.warning("LLM rules resolution failed: %s", exc)
            return None
