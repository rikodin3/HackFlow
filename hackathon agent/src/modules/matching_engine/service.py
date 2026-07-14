"""Orchestration service for HackFlow semantic matching."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from sqlalchemy import func
from sqlalchemy.orm import Session

from src.modules.matching_engine.github_ingestion import evidence_from_github
from src.modules.matching_engine.schemas import (
    EvidenceSourceType,
    FreeAgentMatch,
    LookingForTeamInput,
    LookingForTeamOutput,
    NormalizedSkill,
    RoleSlotStatus,
    SkillCluster,
    SkillEvidenceInput,
    TeamNeedMatch,
    UserSemanticProfile,
    VectorType,
)
from src.modules.matching_engine.scoring import (
    blended_similarity,
    clamp_score,
    embed_with_fallback,
    recency_weight,
    source_weight,
    taxonomy_overlap_multiplier,
)
from src.modules.matching_engine.taxonomy import ROLE_ARCHETYPES, normalize_evidence, normalize_hackathon_requirements
from src.web.models import (
    GitHubUserToken,
    LookingForTeamStatus,
    Project,
    RoleArchetypeRecord,
    SkillEvidenceRecord,
    SkillVectorRecord,
    Team,
    TeamMembership,
    TeamRoleSlot,
    User,
    UserVector,
)
from src.web.services.github_crypto import decrypt_token

logger = logging.getLogger(__name__)


class MatchingEngineService:
    def __init__(self, db: Session):
        self.db = db

    def sync_role_archetypes(self) -> None:
        texts = [role.embedding_text for role in ROLE_ARCHETYPES]
        vectors = embed_with_fallback(texts)
        for role, vector in zip(ROLE_ARCHETYPES, vectors):
            record = self.db.query(RoleArchetypeRecord).filter_by(key=role.key).first()
            if not record:
                record = RoleArchetypeRecord(key=role.key)
                self.db.add(record)
            record.name = role.name
            record.required_concepts = role.required_concepts
            record.optional_concepts = role.optional_concepts
            record.tools = role.tools
            record.minimum_fit_score = role.minimum_fit_score
            record.vector_text = role.embedding_text
            record.vector = vector
        self.db.flush()

    def refresh_user_semantic_profile(
        self,
        user: User,
        include_github: bool = False,
        max_repositories: int = 20,
    ) -> UserSemanticProfile:
        evidence = self._build_profile_evidence(user)
        if include_github:
            token_record = self.db.query(GitHubUserToken).filter_by(user_id=user.id).first()
            if not token_record:
                raise ValueError("GitHub is not connected for this user.")
            token = decrypt_token(token_record.access_token_encrypted)
            evidence.extend(evidence_from_github(token, max_repositories=max_repositories))

        self._upsert_skill_evidence(user.id, evidence)
        profile = self._build_semantic_profile(user.id)
        self._upsert_vectors(profile)
        self.db.commit()
        return profile

    def get_user_semantic_profile(self, user_id: int) -> UserSemanticProfile:
        if not self.db.query(SkillVectorRecord).filter_by(user_id=user_id, vector_type=VectorType.GLOBAL.value).first():
            user = self.db.query(User).filter_by(id=user_id).first()
            if not user:
                raise ValueError("User not found.")
            return self.refresh_user_semantic_profile(user, include_github=False)
        return self._build_semantic_profile(user_id)

    def set_looking_for_team(self, user: User, payload: LookingForTeamInput) -> LookingForTeamOutput:
        record = (
            self.db.query(LookingForTeamStatus)
            .filter_by(user_id=user.id, hackathon_key=payload.hackathon_key.strip())
            .first()
        )
        if not record:
            record = LookingForTeamStatus(user_id=user.id, hackathon_key=payload.hackathon_key.strip())
            self.db.add(record)
        record.looking_for_team = payload.looking_for_team
        record.preferred_roles = payload.preferred_roles
        record.availability_hours = payload.availability_hours
        self.db.commit()
        return LookingForTeamOutput(
            user_id=user.id,
            hackathon_key=record.hackathon_key,
            looking_for_team=record.looking_for_team,
            preferred_roles=record.preferred_roles,
            availability_hours=record.availability_hours,
        )

    def analyze_team_role_gaps(self, team_id: int, hackathon_key: str = "") -> List[Dict[str, object]]:
        self.sync_role_archetypes()
        team = self.db.query(Team).filter_by(id=team_id).first()
        if not team:
            raise ValueError("Team not found.")

        required_roles = self._select_roles_for_team(team)
        members = (
            self.db.query(TeamMembership)
            .filter_by(team_id=team_id, status="active")
            .all()
        )
        output: List[Dict[str, object]] = []

        for role in required_roles:
            role_record = self.db.query(RoleArchetypeRecord).filter_by(key=role.key).first()
            best_user_id = None
            best_score = 0.0
            best_reasons: List[str] = []
            for membership in members:
                self.get_user_semantic_profile(membership.user_id)
                score, reasons = self._score_user_for_role(membership.user_id, role_record)
                if score > best_score:
                    best_user_id = membership.user_id
                    best_score = score
                    best_reasons = reasons

            status = RoleSlotStatus.FILLED if best_score >= role.minimum_fit_score else RoleSlotStatus.UNFILLED
            slot = (
                self.db.query(TeamRoleSlot)
                .filter_by(team_id=team_id, role_archetype_id=role_record.id, hackathon_key=hackathon_key)
                .first()
            )
            if not slot:
                slot = TeamRoleSlot(team_id=team_id, role_archetype_id=role_record.id, hackathon_key=hackathon_key)
                self.db.add(slot)
            slot.status = status.value
            slot.filled_by_user_id = best_user_id if status == RoleSlotStatus.FILLED else None
            slot.missing_role_vector = role_record.vector
            slot.fit_summary = {"best_score": best_score, "reasons": best_reasons}

            output.append(
                {
                    "role_key": role.key,
                    "role_name": role.name,
                    "status": status.value,
                    "best_user_id": best_user_id,
                    "best_score": best_score,
                    "minimum_fit_score": role.minimum_fit_score,
                    "reasons": best_reasons,
                }
            )

        self.db.commit()
        return output

    def suggest_free_agents(self, team_id: int, role_key: str | None = None, hackathon_key: str = "", limit: int = 10) -> List[FreeAgentMatch]:
        gaps = self.analyze_team_role_gaps(team_id, hackathon_key=hackathon_key)
        missing = [gap for gap in gaps if gap["status"] == RoleSlotStatus.UNFILLED.value]
        if role_key:
            missing = [gap for gap in missing if gap["role_key"] == role_key]
        if not missing:
            return []

        current_member_ids = {
            row[0]
            for row in self.db.query(TeamMembership.user_id)
            .filter_by(team_id=team_id, status="active")
            .all()
        }

        availability_query = self.db.query(LookingForTeamStatus).filter_by(looking_for_team=True)
        if hackathon_key:
            availability_query = availability_query.filter_by(hackathon_key=hackathon_key)
        statuses = availability_query.all()

        candidates: List[FreeAgentMatch] = []
        for availability in statuses:
            if availability.user_id in current_member_ids:
                continue
            user = self.db.query(User).filter_by(id=availability.user_id).first()
            if not user:
                continue
            self.get_user_semantic_profile(user.id)
            for gap in missing:
                role_record = self.db.query(RoleArchetypeRecord).filter_by(key=gap["role_key"]).first()
                score, reasons = self._score_user_for_role(user.id, role_record)
                if availability.preferred_roles and role_record.name not in availability.preferred_roles and role_record.key not in availability.preferred_roles:
                    score *= 0.92
                if score <= 0.0:
                    continue
                candidates.append(
                    FreeAgentMatch(
                        user_id=user.id,
                        display_name=(user.profile.display_name if user.profile and user.profile.display_name else user.email),
                        suggested_role=role_record.name,
                        fit_score=clamp_score(score),
                        reasons=reasons[:3],
                        evidence=self._evidence_summaries(user.id, role_record, limit=3),
                    )
                )

        candidates.sort(key=lambda c: c.fit_score, reverse=True)
        return candidates[:limit]

    def teams_that_need_user(self, user_id: int, hackathon_key: str = "", limit: int = 10) -> List[TeamNeedMatch]:
        self.get_user_semantic_profile(user_id)
        query = self.db.query(Team).filter(Team.looking_for_members == True)
        teams = query.all()
        matches: List[TeamNeedMatch] = []
        for team in teams:
            if self.db.query(TeamMembership).filter_by(team_id=team.id, user_id=user_id).first():
                continue
            gaps = self.analyze_team_role_gaps(team.id, hackathon_key=hackathon_key)
            for gap in gaps:
                if gap["status"] != RoleSlotStatus.UNFILLED.value:
                    continue
                role_record = self.db.query(RoleArchetypeRecord).filter_by(key=gap["role_key"]).first()
                score, reasons = self._score_user_for_role(user_id, role_record)
                if score <= 0.0:
                    continue
                matches.append(
                    TeamNeedMatch(
                        team_id=team.id,
                        team_name=team.name,
                        missing_role=role_record.name,
                        fit_score=clamp_score(score),
                        reason=reasons[0] if reasons else f"Your profile matches {role_record.name}.",
                    )
                )
        matches.sort(key=lambda item: item.fit_score, reverse=True)
        return matches[:limit]

    def _build_profile_evidence(self, user: User) -> List[SkillEvidenceInput]:
        profile = user.profile
        evidence: List[SkillEvidenceInput] = []
        if profile:
            for skill in profile.skills or []:
                category, concept, tools = normalize_evidence(skill)
                evidence.append(
                    SkillEvidenceInput(
                        raw_skill=skill,
                        category=category,
                        concept=concept,
                        tools=tools,
                        evidence_type=EvidenceSourceType.SELF_DECLARED,
                        evidence_ref=f"profile:{user.id}:skill:{skill}",
                        observed_at=user.updated_at,
                        confidence=0.65,
                        recency_weight=recency_weight(user.updated_at),
                        source_weight=source_weight(EvidenceSourceType.SELF_DECLARED.value),
                    )
                )
            for domain in profile.domains or []:
                category, concept, tools = normalize_evidence(domain)
                evidence.append(
                    SkillEvidenceInput(
                        raw_skill=domain,
                        category=category,
                        concept=concept,
                        tools=tools,
                        evidence_type=EvidenceSourceType.SELF_DECLARED,
                        evidence_ref=f"profile:{user.id}:domain:{domain}",
                        observed_at=user.updated_at,
                        confidence=0.5,
                        recency_weight=recency_weight(user.updated_at),
                        source_weight=source_weight(EvidenceSourceType.SELF_DECLARED.value),
                    )
                )
            links = profile.links or {}
            for key, value in links.items():
                raw = f"{key} {value}"
                if key.lower() in {"figma", "portfolio", "pitch", "demo", "product"}:
                    category, concept, tools = normalize_evidence(raw)
                    evidence.append(
                        SkillEvidenceInput(
                            raw_skill=raw,
                            category=category,
                            concept=concept,
                            tools=tools,
                            evidence_type=EvidenceSourceType.NON_CODE_EVIDENCE,
                            evidence_ref=f"profile:{user.id}:link:{key}",
                            observed_at=user.updated_at,
                            confidence=0.76,
                            recency_weight=recency_weight(user.updated_at),
                            source_weight=source_weight(EvidenceSourceType.NON_CODE_EVIDENCE.value),
                        )
                    )
        return evidence

    def _upsert_skill_evidence(self, user_id: int, evidence: Iterable[SkillEvidenceInput]) -> None:
        for item in evidence:
            record = (
                self.db.query(SkillEvidenceRecord)
                .filter_by(
                    user_id=user_id,
                    source_type=item.evidence_type.value,
                    source_ref=item.evidence_ref,
                    raw_skill=item.raw_skill,
                )
                .first()
            )
            if not record:
                record = SkillEvidenceRecord(
                    user_id=user_id,
                    source_type=item.evidence_type.value,
                    source_ref=item.evidence_ref,
                    raw_skill=item.raw_skill,
                )
                self.db.add(record)
            record.category = item.category
            record.concept = item.concept
            record.tools = item.tools
            record.confidence = item.confidence
            record.recency_weight = item.recency_weight
            record.source_weight = item.source_weight
            record.contribution_weight = item.contribution_weight
            record.weighted_score = item.weighted_score
            record.observed_at = item.observed_at
            record.extra_metadata = item.metadata
        self.db.flush()

    def _build_semantic_profile(self, user_id: int) -> UserSemanticProfile:
        records = self.db.query(SkillEvidenceRecord).filter_by(user_id=user_id).all()
        evidence = [
            SkillEvidenceInput(
                raw_skill=r.raw_skill,
                category=r.category,
                concept=r.concept,
                tools=r.tools or [],
                evidence_type=EvidenceSourceType(r.source_type),
                evidence_ref=r.source_ref,
                observed_at=r.observed_at,
                confidence=r.confidence,
                recency_weight=r.recency_weight,
                source_weight=r.source_weight,
                contribution_weight=r.contribution_weight,
                metadata=r.extra_metadata or {},
            )
            for r in records
        ]
        from src.modules.matching_engine.taxonomy import merge_skill_evidence

        normalized = merge_skill_evidence(evidence)
        clusters: List[SkillCluster] = []
        for skill in normalized:
            label = f"{skill.category} - {skill.concept}"
            tools = ", ".join(skill.tools)
            clusters.append(
                SkillCluster(
                    label=label,
                    category=skill.category,
                    concept=skill.concept,
                    tools=skill.tools,
                    weighted_score=skill.weighted_score,
                    last_observed_at=skill.last_observed_at,
                    embedding_text=f"{skill.category}: {skill.concept}. Tools: {tools}. Score: {skill.weighted_score}.",
                )
            )
        global_text = ". ".join(
            f"{s.category}: {s.concept} ({', '.join(s.tools)}) score {s.weighted_score}"
            for s in normalized[:20]
        )
        return UserSemanticProfile(
            user_id=user_id,
            normalized_skills=normalized,
            global_embedding_text=global_text,
            skill_clusters=clusters,
        )

    def _upsert_vectors(self, profile: UserSemanticProfile) -> None:
        texts = [profile.global_embedding_text, *[cluster.embedding_text for cluster in profile.skill_clusters]]
        vectors = embed_with_fallback(texts)

        global_record = (
            self.db.query(SkillVectorRecord)
            .filter_by(user_id=profile.user_id, vector_type=VectorType.GLOBAL.value, skill_cluster_label="GLOBAL")
            .first()
        )
        if not global_record:
            global_record = SkillVectorRecord(
                user_id=profile.user_id,
                vector_type=VectorType.GLOBAL.value,
                skill_cluster_label="GLOBAL",
            )
            self.db.add(global_record)
        global_record.vector = vectors[0]
        global_record.vector_text = profile.global_embedding_text
        global_record.weighted_score = max((s.weighted_score for s in profile.normalized_skills), default=0.0)
        global_record.extra_metadata = {"dominant_categories": list({s.category for s in profile.normalized_skills[:5]})}

        legacy = self.db.query(UserVector).filter_by(user_id=profile.user_id).first()
        if not legacy:
            legacy = UserVector(user_id=profile.user_id)
            self.db.add(legacy)
        legacy.vector = vectors[0]

        for cluster, vector in zip(profile.skill_clusters, vectors[1:]):
            record = (
                self.db.query(SkillVectorRecord)
                .filter_by(
                    user_id=profile.user_id,
                    vector_type=VectorType.SUB_VECTOR.value,
                    skill_cluster_label=cluster.label,
                )
                .first()
            )
            if not record:
                record = SkillVectorRecord(
                    user_id=profile.user_id,
                    vector_type=VectorType.SUB_VECTOR.value,
                    skill_cluster_label=cluster.label,
                )
                self.db.add(record)
            record.category = cluster.category
            record.concept = cluster.concept
            record.vector = vector
            record.vector_text = cluster.embedding_text
            record.weighted_score = cluster.weighted_score
            record.last_observed_at = cluster.last_observed_at
            record.extra_metadata = {"tools": cluster.tools}
        self.db.flush()

    def _select_roles_for_team(self, team: Team):
        active_project = self.db.query(Project).filter_by(team_id=team.id).order_by(Project.updated_at.desc()).first()
        text = " ".join(
            [
                team.name or "",
                team.description or "",
                " ".join(team.required_skills or []),
                active_project.hackathon_name if active_project else "",
                active_project.description if active_project else "",
            ]
        )
        requirements = normalize_hackathon_requirements(text, team.required_skills or [])
        concepts = {r.concept for r in requirements}
        selected = []
        for role in ROLE_ARCHETYPES:
            role_terms = set(role.required_concepts + role.optional_concepts + role.tools)
            if role.key in {"product_manager", "pitch_lead"} or concepts & role_terms:
                selected.append(role)
        if not any(role.key == "frontend_engineer" for role in selected):
            selected.append(next(r for r in ROLE_ARCHETYPES if r.key == "frontend_engineer"))
        if not any(role.key == "backend_engineer" for role in selected):
            selected.append(next(r for r in ROLE_ARCHETYPES if r.key == "backend_engineer"))
        return selected[:6]

    def _score_user_for_role(self, user_id: int, role: RoleArchetypeRecord) -> Tuple[float, List[str]]:
        vectors = self.db.query(SkillVectorRecord).filter_by(user_id=user_id).all()
        if not vectors:
            return 0.0, []
        role_terms = [role.name, *(role.required_concepts or []), *(role.optional_concepts or []), *(role.tools or [])]
        best_score = 0.0
        best_vector = None
        for vector_record in vectors:
            candidate_terms = [
                vector_record.category or "",
                vector_record.concept or "",
                *((vector_record.extra_metadata or {}).get("tools") or []),
            ]
            similarity = blended_similarity(
                role.vector_text,
                vector_record.vector_text,
                role.vector,
                vector_record.vector,
            )
            overlap = taxonomy_overlap_multiplier(role_terms, candidate_terms)
            score = clamp_score(similarity * overlap * min(max(vector_record.weighted_score, 0.65), 1.2))
            if score > best_score:
                best_score = score
                best_vector = vector_record
        reasons = []
        if best_vector:
            reasons.append(f"Best match on {best_vector.skill_cluster_label}.")
            if best_vector.last_observed_at:
                reasons.append(f"Recent evidence last observed on {best_vector.last_observed_at.date().isoformat()}.")
            tools = (best_vector.extra_metadata or {}).get("tools") or []
            if tools:
                reasons.append(f"Tool overlap includes {', '.join(tools[:4])}.")
        return best_score, reasons

    def _evidence_summaries(self, user_id: int, role: RoleArchetypeRecord, limit: int = 3) -> List[str]:
        terms = {t.lower() for t in [*(role.required_concepts or []), *(role.optional_concepts or []), *(role.tools or [])]}
        records = self.db.query(SkillEvidenceRecord).filter_by(user_id=user_id).order_by(SkillEvidenceRecord.weighted_score.desc()).all()
        summaries = []
        for record in records:
            record_terms = {record.category.lower(), record.concept.lower(), *[t.lower() for t in record.tools or []]}
            if terms and not terms & record_terms:
                continue
            summaries.append(f"{record.source_type}: {record.raw_skill} ({record.source_ref})")
            if len(summaries) >= limit:
                break
        return summaries
