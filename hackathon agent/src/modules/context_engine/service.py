"""Context Engine service — the orchestrator for Module A.

This is the primary entry point for extracting a HackathonContext from a URL.
It implements the full flow: cache check → scrape → LLM extract → fallback → persist.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.orm import Session

from src.modules.shared.schemas import HackathonContext
from src.modules.context_engine.scraper import scrape_hackathon_pages
from src.modules.context_engine.extractor import extract_via_llm, extract_via_regex

logger = logging.getLogger(__name__)

# Cache TTL: don't re-scrape within this window
DEFAULT_CACHE_TTL_HOURS = 6


def _load_cached_context(
    db: Session,
    hackathon_url: str,
    ttl_hours: int = DEFAULT_CACHE_TTL_HOURS,
) -> Optional[HackathonContext]:
    """Load a cached HackathonContext from the database if fresh enough."""
    try:
        from src.web.models import HackathonContextRecord

        record = (
            db.query(HackathonContextRecord)
            .filter_by(hackathon_url=hackathon_url)
            .first()
        )
        if not record:
            return None

        # Check freshness
        if record.scraped_at:
            scraped_at = record.scraped_at
            if scraped_at.tzinfo is None:
                scraped_at = scraped_at.replace(tzinfo=timezone.utc)
            cutoff = datetime.now(timezone.utc) - timedelta(hours=ttl_hours)
            if scraped_at < cutoff:
                logger.info("Cached context for %s is stale (scraped at %s)", hackathon_url, scraped_at)
                return None

        # Reconstruct HackathonContext from the DB record
        return HackathonContext(
            hackathon_name=record.hackathon_name or "Unknown",
            organizer=record.organizer or "Unknown",
            url=record.hackathon_url,
            eligibility=record.eligibility or {},
            deadlines=record.deadlines or {},
            submission_deliverables=record.submission_deliverables or {},
            technology_constraints=record.technology_constraints or {},
            judging_criteria=record.judging_criteria or [],
            prizes=record.prizes or [],
            time_limit_hours=record.time_limit_hours,
            rules_summary=record.rules_summary or "",
            extraction_confidence=record.extraction_confidence or 0.0,
            warnings=record.warnings or [],
            raw_scraped_text=record.raw_scraped_text or "",
            scraped_at=record.scraped_at.isoformat() if record.scraped_at else "",
            source_urls=record.source_urls or [],
        )
    except Exception as exc:
        logger.warning("Failed to load cached context: %s", exc)
        return None


def _persist_context(db: Session, context: HackathonContext) -> None:
    """Save or update a HackathonContext in the database."""
    try:
        from src.web.models import HackathonContextRecord

        now = datetime.now(timezone.utc)

        existing = (
            db.query(HackathonContextRecord)
            .filter_by(hackathon_url=context.url)
            .first()
        )

        if existing:
            existing.hackathon_name = context.hackathon_name
            existing.organizer = context.organizer
            existing.eligibility = context.eligibility.model_dump()
            existing.deadlines = context.deadlines.model_dump()
            existing.submission_deliverables = context.submission_deliverables.model_dump()
            existing.technology_constraints = context.technology_constraints.model_dump()
            existing.judging_criteria = [c.model_dump() for c in context.judging_criteria]
            existing.prizes = [p.model_dump() for p in context.prizes]
            existing.time_limit_hours = context.time_limit_hours
            existing.rules_summary = context.rules_summary
            existing.extraction_confidence = context.extraction_confidence
            existing.warnings = context.warnings
            existing.raw_scraped_text = context.raw_scraped_text
            existing.source_urls = context.source_urls
            existing.scraped_at = now
            existing.updated_at = now
        else:
            record = HackathonContextRecord(
                hackathon_url=context.url,
                hackathon_name=context.hackathon_name,
                organizer=context.organizer,
                eligibility=context.eligibility.model_dump(),
                deadlines=context.deadlines.model_dump(),
                submission_deliverables=context.submission_deliverables.model_dump(),
                technology_constraints=context.technology_constraints.model_dump(),
                judging_criteria=[c.model_dump() for c in context.judging_criteria],
                prizes=[p.model_dump() for p in context.prizes],
                time_limit_hours=context.time_limit_hours,
                rules_summary=context.rules_summary,
                extraction_confidence=context.extraction_confidence,
                warnings=context.warnings,
                raw_scraped_text=context.raw_scraped_text,
                source_urls=context.source_urls,
                scraped_at=now,
                created_at=now,
                updated_at=now,
            )
            db.add(record)

        db.commit()
        logger.info("Persisted context for %s (confidence: %.2f)", context.url, context.extraction_confidence)

    except Exception as exc:
        db.rollback()
        logger.error("Failed to persist context for %s: %s", context.url, exc)


def extract_hackathon_context(
    hackathon_url: str,
    db: Optional[Session] = None,
    force_rescrape: bool = False,
) -> HackathonContext:
    """Extract a structured HackathonContext from a hackathon URL.

    This is the primary entry point for Module A. The full flow is:
    1. Check DB cache (skip if force_rescrape=True)
    2. Scrape hackathon pages via crawl4ai
    3. Extract structured data via Groq LLM
    4. Fall back to regex extraction if LLM fails
    5. Persist to database
    6. Return validated HackathonContext

    Args:
        hackathon_url: The base URL of the hackathon.
        db: Optional SQLAlchemy session for caching. If None, no caching.
        force_rescrape: If True, bypass cache and re-scrape.

    Returns:
        A validated HackathonContext. Never raises — returns a degraded
        context with appropriate warnings on failure.
    """
    url = (hackathon_url or "").strip().rstrip("/")
    if not url:
        return HackathonContext(
            extraction_confidence=0.0,
            warnings=["No hackathon URL provided."],
        )

    # 1. Check cache
    if db and not force_rescrape:
        cached = _load_cached_context(db, url)
        if cached:
            logger.info("Using cached context for %s", url)
            return cached

    # 2. Scrape
    logger.info("Scraping hackathon pages for %s", url)
    scrape_result = scrape_hackathon_pages(url)

    # 3. If scraping completely failed, return a minimal context
    if not scrape_result.text.strip():
        context = HackathonContext(
            url=url,
            extraction_confidence=0.0,
            warnings=scrape_result.warnings + [
                "Complete scrape failure. All downstream modules will operate in degraded mode."
            ],
            source_urls=scrape_result.source_urls,
        )
        if db:
            _persist_context(db, context)
        return context

    # 4. Attempt LLM extraction
    context = extract_via_llm(
        raw_text=scrape_result.text,
        url=url,
        source_urls=scrape_result.source_urls,
    )

    if context is not None:
        # Merge scraper warnings into context warnings
        context.warnings = scrape_result.warnings + context.warnings
        logger.info(
            "LLM extraction successful for %s (confidence: %.2f)",
            url,
            context.extraction_confidence,
        )
    else:
        # 5. Regex fallback
        logger.info("LLM extraction failed for %s, using regex fallback", url)
        context = extract_via_regex(
            raw_text=scrape_result.text,
            url=url,
            source_urls=scrape_result.source_urls,
        )
        context.warnings = scrape_result.warnings + context.warnings

    # 6. Add low-confidence warning if applicable
    if context.extraction_confidence < 0.3:
        context.warnings.append(
            "LOW CONFIDENCE: Extracted data may be incomplete. "
            "Consider manually reviewing the hackathon rules page."
        )

    # 7. Persist
    if db:
        _persist_context(db, context)

    return context


__all__ = ["extract_hackathon_context"]
