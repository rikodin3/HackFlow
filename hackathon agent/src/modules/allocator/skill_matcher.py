"""Skill matching helper for the Workforce Allocator (Module C).

Computes compatibility scores between task skill requirements and team member
skills using HackFlow's semantic taxonomy before falling back to lexical match.
"""

from __future__ import annotations

from typing import List, Set

from src.modules.matching_engine.scoring import lexical_similarity
from src.modules.matching_engine.taxonomy import normalize_evidence


def _semantic_terms(skill: str) -> Set[str]:
    category, concept, tools = normalize_evidence(skill)
    return {
        skill.strip().lower(),
        category.lower(),
        concept.lower(),
        *[tool.lower() for tool in tools],
    }


def score_skill_match(required_skills: List[str], member_skills: List[str]) -> float:
    """Compute compatibility score between required task skills and member skills.

    Returns:
        A float between 0.0 and 1.0 representing the ratio of required skills matched.
        If a task requires no skills, returns 1.0 (any member is compatible).
    """
    if not required_skills:
        return 1.0

    req_set = {s.strip().lower() for s in required_skills if s.strip()}
    mem_set = {s.strip().lower() for s in member_skills if s.strip()}

    if not req_set:
        return 1.0

    matched_score = 0.0
    for req_skill in req_set:
        req_terms = _semantic_terms(req_skill)
        if req_skill in mem_set:
            matched_score += 1.0
            continue

        best = 0.0
        for mem_skill in mem_set:
            mem_terms = _semantic_terms(mem_skill)
            if req_terms & mem_terms:
                best = max(best, 0.95)
                continue
            if req_skill in mem_skill or mem_skill in req_skill:
                best = max(best, 0.8)
                continue
            best = max(best, lexical_similarity(req_skill, mem_skill))
        matched_score += best

    return round(min(matched_score / len(req_set), 1.0), 2)
