"""LLM-based structured extraction from raw hackathon text.

This module takes the raw text from the scraper and uses the Groq LLM
to extract a validated HackathonContext. It includes a regex-based
fallback for when the LLM is unavailable or produces invalid output.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Optional

from src.modules.shared.schemas import (
    HackathonContext,
    Eligibility,
    Deadlines,
    SubmissionDeliverables,
    TechnologyConstraints,
    JudgingCriterion,
    Prize,
)
from src.modules.shared.prompts import SCRAPER_EXTRACTION_PROMPT
from src.settings import Settings

logger = logging.getLogger(__name__)
settings = Settings()


def _extract_json_from_response(text: str) -> Optional[dict]:
    """Parse JSON from an LLM response, handling markdown code fences."""
    cleaned = (text or "").strip()
    if not cleaned:
        return None

    # Remove markdown code fences if present
    if cleaned.startswith("```"):
        matches = re.findall(
            r"```(?:json)?\s*(.*?)```", cleaned, flags=re.DOTALL | re.IGNORECASE
        )
        if matches:
            cleaned = matches[0].strip()

    # Find the first JSON object
    brace_start = cleaned.find("{")
    if brace_start == -1:
        return None

    # Find the matching closing brace
    depth = 0
    for i in range(brace_start, len(cleaned)):
        if cleaned[i] == "{":
            depth += 1
        elif cleaned[i] == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(cleaned[brace_start : i + 1])
                except json.JSONDecodeError:
                    return None

    return None


def extract_via_llm(
    raw_text: str,
    url: str = "",
    source_urls: Optional[list] = None,
) -> Optional[HackathonContext]:
    """Extract a HackathonContext from raw text using the Groq LLM.

    Returns None if the LLM call fails or produces invalid output.
    The caller should fall back to regex extraction in that case.
    """
    if not raw_text or len(raw_text.strip()) < 50:
        logger.warning("Raw text too short for LLM extraction (%d chars)", len(raw_text))
        return None

    try:
        from src.modules.shared.llm_client import invoke_llm_json

        # Truncate to avoid token limits (12k chars ≈ 3k tokens)
        truncated_text = raw_text[:12000]

        response_content = invoke_llm_json(
            model=settings.MODEL_HEAVYWEIGHT,
            system_prompt=SCRAPER_EXTRACTION_PROMPT,
            user_message=f"Extract hackathon rules from the following scraped text:\n\n{truncated_text}",
            temperature=0.0,
            max_tokens=4096,
        )

        payload = _extract_json_from_response(response_content)
        if payload is None:
            logger.warning("LLM response did not contain valid JSON")
            return None

        # Inject metadata not available in the LLM output
        payload["url"] = url
        payload["raw_scraped_text"] = raw_text
        payload["source_urls"] = source_urls or []

        context = HackathonContext.model_validate(payload)
        return context

    except ImportError:
        logger.warning("LLM client unavailable (missing dependency)")
        return None
    except ValueError as exc:
        logger.warning("LLM client configuration error: %s", exc)
        return None
    except Exception as exc:
        logger.warning("LLM extraction failed: %s", exc)
        return None


def extract_via_regex(
    raw_text: str,
    url: str = "",
    source_urls: Optional[list] = None,
) -> HackathonContext:
    """Regex-based fallback extraction when LLM is unavailable.

    This is intentionally conservative — it extracts only what it can
    confidently identify via patterns, leaving everything else as null/empty.
    """
    text = raw_text or ""
    warnings = ["Using regex fallback extraction. Results may be incomplete."]

    # --- Hackathon name ---
    name = "Unknown"
    # Try to find a prominent title-like line near the start
    first_lines = text[:500].split("\n")
    for line in first_lines:
        stripped = line.strip()
        if 10 < len(stripped) < 100 and not stripped.startswith("http"):
            name = stripped
            break

    # --- Time limit ---
    time_limit = None
    hours_match = re.search(
        r"(\d+(?:\.\d+)?)\s*(?:hours?|hrs?|h)\b", text, flags=re.IGNORECASE
    )
    if hours_match:
        time_limit = float(hours_match.group(1))

    # --- Team size ---
    team_min = None
    team_max = None
    team_match = re.search(
        r"team(?:s)?\s*(?:of|size|:)?\s*(?:up\s*to\s*)?(\d+)(?:\s*[-–to]+\s*(\d+))?",
        text,
        flags=re.IGNORECASE,
    )
    if team_match:
        if team_match.group(2):
            team_min = int(team_match.group(1))
            team_max = int(team_match.group(2))
        else:
            team_max = int(team_match.group(1))

    # --- Deadlines ---
    deadline = None
    deadline_patterns = [
        r"(?:submission|submit|due|deadline)[:\s]*(\w+\s+\d+[,\s]*\d{4})",
        r"(?:ends?|closes?)[:\s]*(\w+\s+\d+[,\s]*\d{4})",
    ]
    for pattern in deadline_patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            deadline = match.group(1).strip()
            break

    # --- Technology constraints ---
    required_tech = []
    prohibited_tech = []
    tech_markers = [
        "Python", "JavaScript", "TypeScript", "React", "Node.js", "FastAPI",
        "Django", "Flask", "Docker", "Kubernetes", "PostgreSQL", "MongoDB",
        "OpenAI", "Groq", "TensorFlow", "PyTorch", "AWS", "GCP", "Azure",
    ]
    for tech in tech_markers:
        if re.search(rf"\b{re.escape(tech)}\b", text, flags=re.IGNORECASE):
            # Check if it appears in a "must use" context
            must_pattern = rf"(?:must|required|mandatory).*\b{re.escape(tech)}\b"
            if re.search(must_pattern, text, flags=re.IGNORECASE):
                required_tech.append(tech)

    # Check for prohibitions
    prohibit_patterns = [
        r"(?:not\s+allowed|prohibited|banned|forbidden)[:\s]*(.*)",
        r"(?:cannot|must\s+not)\s+use\s+(.*)",
    ]
    for pattern in prohibit_patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            prohibited_text = match.group(1)[:200]
            for tech in tech_markers:
                if tech.lower() in prohibited_text.lower():
                    prohibited_tech.append(tech)

    # --- Judging criteria ---
    criteria = []
    criteria_markers = [
        "innovation", "creativity", "impact", "feasibility", "technical",
        "presentation", "demo", "design", "scalability", "originality",
        "business value", "user experience", "completeness",
    ]
    for marker in criteria_markers:
        if re.search(rf"\b{re.escape(marker)}\b", text, flags=re.IGNORECASE):
            criteria.append(JudgingCriterion(criterion=marker.title()))

    # --- Prizes ---
    prizes = []
    prize_pattern = re.findall(
        r"(?:[\$€£₹¥])[\s]*([\d,]+(?:\.\d+)?)",
        text,
    )
    for idx, amount_str in enumerate(prize_pattern[:5]):  # Max 5 prizes
        try:
            amount = float(amount_str.replace(",", ""))
            place = f"Prize {idx + 1}" if idx > 0 else "Grand Prize"
            prizes.append(Prize(place=place, amount=amount))
        except ValueError:
            pass

    # --- Build summary ---
    summary_parts = []
    if time_limit:
        summary_parts.append(f"{time_limit:.0f}-hour hackathon")
    if team_max:
        summary_parts.append(f"teams of up to {team_max}")
    if deadline:
        summary_parts.append(f"submission deadline: {deadline}")
    if required_tech:
        summary_parts.append(f"must use: {', '.join(required_tech)}")

    rules_summary = ". ".join(summary_parts) + "." if summary_parts else ""

    return HackathonContext(
        hackathon_name=name,
        organizer="Unknown",
        url=url,
        eligibility=Eligibility(
            team_size_min=team_min,
            team_size_max=team_max,
        ),
        deadlines=Deadlines(
            submission_deadline=deadline,
        ),
        submission_deliverables=SubmissionDeliverables(),
        technology_constraints=TechnologyConstraints(
            required_technologies=required_tech,
            prohibited_technologies=prohibited_tech,
        ),
        judging_criteria=criteria,
        prizes=prizes,
        time_limit_hours=time_limit,
        rules_summary=rules_summary,
        extraction_confidence=0.2,  # Low confidence for regex fallback
        warnings=warnings,
        raw_scraped_text=raw_text,
        source_urls=source_urls or [],
    )


__all__ = ["extract_via_llm", "extract_via_regex"]
