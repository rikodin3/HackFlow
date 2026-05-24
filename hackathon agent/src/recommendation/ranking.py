"""Hybrid ranking using TF-IDF and embeddings."""

import logging
from typing import List, Tuple, Optional

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from src.schemas import Hackathon
from src.schemas import UserProfile
from src.settings import Settings
from src.recommendation.embeddings import build_hackathon_text, embed_texts

logger = logging.getLogger(__name__)
settings = Settings()


def _build_user_text(profile: UserProfile) -> str:
    parts = [
        f"skill_level {profile.skill_level}",
        f"availability {profile.availability_mode}",
        f"location {profile.location}" if profile.location else "",
        "tech_stack " + " ".join(profile.tech_stack),
        "domains " + " ".join(profile.domains),
        "goals " + " ".join(profile.goals),
    ]
    return " ".join(p for p in parts if p).strip()


def _compute_tfidf_scores(user_text: str, hackathon_texts: List[str]) -> List[float]:
    if not hackathon_texts:
        return []

    vectorizer = TfidfVectorizer(stop_words="english")
    vectors = vectorizer.fit_transform([user_text] + hackathon_texts)
    sims = cosine_similarity(vectors[0:1], vectors[1:]).flatten()
    return [float(s) for s in sims]


def _compute_embedding_scores(
    user_text: str,
    hackathons: List[Hackathon],
    hackathon_texts: List[str],
) -> Tuple[List[float], bool]:
    if not hackathon_texts:
        return [], False

    user_vecs, has_embeddings = embed_texts([user_text])
    if not has_embeddings or not user_vecs:
        return [0.0] * len(hackathon_texts), False

    user_vec = np.asarray(user_vecs[0], dtype=np.float32)
    vectors: List[Optional[np.ndarray]] = [None] * len(hackathons)
    missing_texts: List[str] = []
    missing_indices: List[int] = []

    for idx, hackathon in enumerate(hackathons):
        emb = getattr(hackathon, "embedding", None)
        if isinstance(emb, list) and emb:
            vectors[idx] = np.asarray(emb, dtype=np.float32)
        else:
            missing_indices.append(idx)
            missing_texts.append(hackathon_texts[idx])

    if missing_texts:
        new_vecs, ok = embed_texts(missing_texts)
        if ok and len(new_vecs) == len(missing_texts):
            for j, idx in enumerate(missing_indices):
                vec = np.asarray(new_vecs[j], dtype=np.float32)
                vectors[idx] = vec
                hackathons[idx].embedding = vec.tolist()

    sims: List[float] = []
    for vec in vectors:
        if vec is None or vec.size == 0:
            sims.append(0.0)
            continue
        norm = np.linalg.norm(vec)
        if not np.isclose(norm, 1.0, atol=1e-2):
            vec = vec / (norm if norm > 0 else 1.0)
        sims.append(float(np.dot(vec, user_vec)))

    sims = (np.array(sims) + 1.0) / 2.0
    return [float(s) for s in sims], True


def apply_hybrid_ranking(profile: UserProfile, hackathons: List[Hackathon]) -> List[Hackathon]:
    if not hackathons:
        return []

    user_text = _build_user_text(profile)
    hackathon_texts = [build_hackathon_text(h) for h in hackathons]

    tfidf_scores = _compute_tfidf_scores(user_text, hackathon_texts)
    embedding_scores, has_embeddings = _compute_embedding_scores(user_text, hackathons, hackathon_texts)

    # Normalization for Prize and Popularity
    prizes = np.array([h.prize_value for h in hackathons])
    regs = np.array([h.registrations_count for h in hackathons])
    
    # Log scale normalization to handle large ranges and diminish outliers
    prize_scores = np.log1p(prizes) / np.log1p(max(prizes) if len(prizes) > 0 and max(prizes) > 0 else 1.0)
    pop_scores = np.log1p(regs) / np.log1p(max(regs) if len(regs) > 0 and max(regs) > 0 else 1.0)
    
    # Add a boost for featured hackathons
    featured_boost = np.array([0.1 if h.featured else 0.0 for h in hackathons])

    tfidf_weight = settings.RANKING_TFIDF_WEIGHT
    embedding_weight = settings.RANKING_EMBEDDING_WEIGHT if has_embeddings else 0.0
    prize_weight = settings.RANKING_PRIZE_WEIGHT
    pop_weight = settings.RANKING_POPULARITY_WEIGHT

    total = tfidf_weight + embedding_weight + prize_weight + pop_weight
    
    for idx, hackathon in enumerate(hackathons):
        t_score = tfidf_scores[idx] if idx < len(tfidf_scores) else 0.0
        e_score = embedding_scores[idx] if idx < len(embedding_scores) else 0.0
        p_score = prize_scores[idx]
        r_score = pop_scores[idx]
        f_boost = featured_boost[idx]

        # Store individual scores for debugging/reporting
        hackathon.tfidf_score = round(float(t_score), 4)
        hackathon.embedding_score = round(float(e_score), 4)
        hackathon.prize_score = round(float(p_score), 4)
        hackathon.popularity_score = round(float(r_score), 4)

        combined = (
            (tfidf_weight * t_score) + 
            (embedding_weight * e_score) + 
            (prize_weight * p_score) + 
            (pop_weight * r_score)
        ) / total
        
        # Add featured boost at the end
        hackathon.relevance_score = round(float(min(1.0, combined + f_boost)), 4)

    return hackathons
