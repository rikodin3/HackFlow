"""Deterministic taxonomy and normalization helpers for HackFlow matching."""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import datetime
from typing import Dict, Iterable, List, Tuple

from src.modules.matching_engine.schemas import (
    HackathonRequirement,
    NormalizedSkill,
    RoleArchetype,
    SkillEvidenceInput,
)


_ALIASES: Dict[str, Tuple[str, str, List[str]]] = {
    "agent": ("AI/LLM", "Agentic Workflows", []),
    "agentic": ("AI/LLM", "Agentic Workflows", []),
    "tool calling": ("AI/LLM", "Tool Calling", []),
    "function calling": ("AI/LLM", "Tool Calling", []),
    "rag": ("AI/LLM", "Retrieval Augmented Generation", []),
    "retrieval": ("AI/LLM", "Retrieval Augmented Generation", []),
    "vector": ("AI/LLM", "Vector Search", []),
    "embedding": ("AI/LLM", "Vector Search", []),
    "gemini": ("AI/LLM", "Gemini API", ["Gemini API"]),
    "google ai": ("AI/LLM", "Gemini API", ["Gemini API"]),
    "google ai ultra": ("AI/LLM", "Agentic Workflows", ["Gemini API"]),
    "langchain": ("AI/LLM", "Agentic Workflows", ["LangChain"]),
    "crewai": ("AI/LLM", "Agentic Workflows", ["CrewAI"]),
    "autogen": ("AI/LLM", "Agentic Workflows", ["AutoGen"]),
    "openai": ("AI/LLM", "LLM APIs", ["OpenAI API"]),
    "fastapi": ("Backend", "API Development", ["FastAPI"]),
    "django": ("Backend", "API Development", ["Django"]),
    "flask": ("Backend", "API Development", ["Flask"]),
    "node": ("Backend", "API Development", ["Node.js"]),
    "express": ("Backend", "API Development", ["Express"]),
    "postgres": ("Backend", "Relational Databases", ["PostgreSQL"]),
    "supabase": ("Backend", "Backend-as-a-Service", ["Supabase"]),
    "react": ("Frontend", "React UI", ["React"]),
    "next": ("Frontend", "React UI", ["Next.js"]),
    "tailwind": ("Frontend", "Styling", ["Tailwind CSS"]),
    "figma": ("Design", "UI/UX Design", ["Figma"]),
    "ux": ("Design", "UI/UX Design", []),
    "ui/ux": ("Design", "UI/UX Design", []),
    "docker": ("Cloud", "Containerization", ["Docker"]),
    "aws": ("Cloud", "Cloud Deployment", ["AWS"]),
    "gcp": ("Cloud", "Cloud Deployment", ["Google Cloud"]),
    "vercel": ("Cloud", "Web Deployment", ["Vercel"]),
    "pitch": ("Go-To-Market", "Pitching", []),
    "demo": ("Go-To-Market", "Demo Storytelling", []),
    "product": ("Product", "Product Management", []),
    "roadmap": ("Product", "Product Management", []),
}


ROLE_ARCHETYPES: List[RoleArchetype] = [
    RoleArchetype(
        key="ai_engineer",
        name="AI Engineer",
        required_concepts=["Agentic Workflows", "Retrieval Augmented Generation", "LLM APIs"],
        optional_concepts=["Tool Calling", "Multimodal AI", "LLM Evaluation"],
        tools=["LangChain", "CrewAI", "AutoGen", "Gemini API", "OpenAI API"],
    ),
    RoleArchetype(
        key="backend_engineer",
        name="Backend Engineer",
        required_concepts=["API Development", "Relational Databases", "Service Orchestration"],
        optional_concepts=["Authentication", "Caching"],
        tools=["FastAPI", "Django", "Flask", "Node.js", "PostgreSQL"],
    ),
    RoleArchetype(
        key="frontend_engineer",
        name="Frontend Engineer",
        required_concepts=["React UI", "Styling", "Client State"],
        optional_concepts=["Accessibility", "Frontend Testing"],
        tools=["React", "Next.js", "Tailwind CSS", "TypeScript"],
    ),
    RoleArchetype(
        key="cloud_architect",
        name="Cloud Architect",
        required_concepts=["Cloud Deployment", "Containerization", "CI/CD"],
        optional_concepts=["Observability", "Infrastructure Automation"],
        tools=["Docker", "AWS", "Google Cloud", "Vercel"],
    ),
    RoleArchetype(
        key="data_engineer",
        name="Data Engineer",
        required_concepts=["Data Pipelines", "Vector Search", "ETL"],
        optional_concepts=["Analytics", "Streaming"],
        tools=["PostgreSQL", "Pinecone", "FAISS", "pgvector"],
    ),
    RoleArchetype(
        key="product_manager",
        name="Product Manager",
        required_concepts=["Product Management", "Scope Management", "Judging Alignment"],
        optional_concepts=["User Research", "Roadmapping"],
        tools=[],
    ),
    RoleArchetype(
        key="ui_ux_designer",
        name="UI/UX Designer",
        required_concepts=["UI/UX Design", "Interaction Design", "Prototyping"],
        optional_concepts=["Design Systems", "Usability Testing"],
        tools=["Figma"],
    ),
    RoleArchetype(
        key="pitch_lead",
        name="Pitch Lead",
        required_concepts=["Pitching", "Demo Storytelling", "Presentation"],
        optional_concepts=["Slide Design", "Market Positioning"],
        tools=[],
    ),
]


def canonicalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").strip().lower())


def infer_taxonomy(raw: str) -> Tuple[str, str, List[str]]:
    text = canonicalize_text(raw)
    if not text:
        return "General", "General", []
    for key, mapping in _ALIASES.items():
        if key in text:
            return mapping
    if any(token in text for token in ["api", "server", "auth", "database"]):
        return "Backend", "API Development", []
    if any(token in text for token in ["frontend", "css", "component"]):
        return "Frontend", "Frontend Engineering", []
    if any(token in text for token in ["cloud", "deploy", "infra"]):
        return "Cloud", "Cloud Deployment", []
    return "General", raw.strip(), []


def normalize_evidence(raw_skill: str, existing_tools: Iterable[str] | None = None) -> Tuple[str, str, List[str]]:
    category, concept, inferred_tools = infer_taxonomy(raw_skill)
    tools = list(dict.fromkeys([*(existing_tools or []), *inferred_tools]))
    return category, concept, tools


def merge_skill_evidence(evidence: Iterable[SkillEvidenceInput]) -> List[NormalizedSkill]:
    grouped: Dict[Tuple[str, str], List[SkillEvidenceInput]] = defaultdict(list)
    for item in evidence:
        category, concept, tools = normalize_evidence(
            " ".join([item.raw_skill, item.category, item.concept, " ".join(item.tools)]),
            item.tools,
        )
        item.category = category
        item.concept = concept
        item.tools = tools
        grouped[(category, concept)].append(item)

    normalized: List[NormalizedSkill] = []
    for (category, concept), items in grouped.items():
        score = sum(i.weighted_score for i in items) / max(len(items), 1)
        score += min(len(items) - 1, 4) * 0.04
        tools: List[str] = []
        last_observed_at: datetime | None = None
        for item in items:
            tools.extend(item.tools)
            if item.observed_at and (last_observed_at is None or item.observed_at > last_observed_at):
                last_observed_at = item.observed_at
        normalized.append(
            NormalizedSkill(
                category=category,
                concept=concept,
                tools=sorted(set(t for t in tools if t)),
                weighted_score=round(min(score, 1.5), 4),
                evidence_count=len(items),
                last_observed_at=last_observed_at,
            )
        )

    normalized.sort(key=lambda s: (s.weighted_score, s.evidence_count), reverse=True)
    return normalized


def normalize_hackathon_requirements(raw: str, tags: Iterable[str] | None = None) -> List[HackathonRequirement]:
    text = " ".join([raw or "", " ".join(tags or [])])
    requirements: Dict[Tuple[str, str], HackathonRequirement] = {}
    for key, (category, concept, tools) in _ALIASES.items():
        if key in canonicalize_text(text):
            importance = 0.95 if key in {"google ai ultra", "agentic", "agent", "gemini"} else 0.75
            requirements[(category, concept)] = HackathonRequirement(
                category=category,
                concept=concept,
                tools=tools,
                required_level="ADVANCED" if importance >= 0.9 else "INTERMEDIATE",
                importance=importance,
            )

    if not requirements:
        category, concept, tools = infer_taxonomy(text)
        requirements[(category, concept)] = HackathonRequirement(
            category=category,
            concept=concept,
            tools=tools,
            importance=0.65,
        )

    return sorted(requirements.values(), key=lambda r: r.importance, reverse=True)


def get_role_archetype(key_or_name: str) -> RoleArchetype | None:
    needle = canonicalize_text(key_or_name).replace(" ", "_")
    for role in ROLE_ARCHETYPES:
        if role.key == needle or canonicalize_text(role.name).replace(" ", "_") == needle:
            return role
    return None
