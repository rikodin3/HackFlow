"""Graph Nodes. These are the "workers" in the agent system."""

import logging
from datetime import datetime, timezone
from typing import List, Literal, Optional

from .state import AgentState
from src.scrapers import DevpostScraper, MlhScraper, UnstopScraper
from src.recommendation.ranking import apply_hybrid_ranking
from src.memory import Memory
from src.cache import ScrapeCache
from src.settings import Settings
from src.recommendation.embeddings import build_hackathon_text, embed_texts
from src.schemas import Recommendation

logger = logging.getLogger(__name__)

memory_system = None
cache_meta = None
settings = Settings()
CACHE_KEY = "global"


def _memory() -> Memory:
    global memory_system
    if memory_system is None:
        memory_system = Memory()
    return memory_system


def _cache() -> ScrapeCache:
    global cache_meta
    if cache_meta is None:
        cache_meta = ScrapeCache()
    return cache_meta


def _dedupe_hackathons(hackathons: List) -> List:
    seen = set()
    unique = []
    for h in hackathons:
        url = str(getattr(h, "url", "") or "").strip().lower()
        key = url if url else f"{getattr(h, 'platform', '')}:{getattr(h, 'name', '')}".strip().lower()
        if not key or key in seen:
            continue
        seen.add(key)
        unique.append(h)
    return unique


def _attach_embeddings(hackathons: List) -> int:
    missing = []
    texts = []
    for hackathon in hackathons:
        if getattr(hackathon, "embedding", None):
            continue
        texts.append(build_hackathon_text(hackathon))
        missing.append(hackathon)

    if not missing:
        return 0

    vectors, ok = embed_texts(texts)
    if not ok or len(vectors) != len(missing):
        return 0

    for hackathon, vec in zip(missing, vectors):
        hackathon.embedding = vec

    return len(missing)


def _try_parse_date(date_str: str) -> Optional[datetime]:
    if not date_str:
        return None
    
    date_str_clean = date_str.strip()
    now_year = datetime.now(timezone.utc).year

    # Try standard formats with year
    for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M:%SZ", "%b %d, %Y", "%B %d, %Y", "%d %b %Y", "%d %B %Y"):
        try:
            dt = datetime.strptime(date_str_clean, fmt)
            return dt.replace(tzinfo=timezone.utc)
        except ValueError:
            continue

    # Try formats without year (e.g. "Nov 15" or "November 15")
    for fmt in ("%b %d", "%B %d", "%d %b", "%d %B"):
        try:
            parsed = datetime.strptime(date_str_clean, fmt)
            return parsed.replace(year=now_year, tzinfo=timezone.utc)
        except ValueError:
            continue

    return None


def _parse_iso_datetime(date_str: Optional[str]) -> Optional[datetime]:
    if not date_str:
        return None
    try:
        dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def _extract_end_date_from_description(description: Optional[str]) -> Optional[datetime]:
    if not description:
        return None
    import re
    # Support various separators like ' - ', ' – ', ' — ', ' to '
    parts = re.split(r'\s*(?:-|–|—|to)\s*', description)
    if len(parts) < 2:
        return None
    
    end_date_str = parts[-1].strip()
    parsed = _try_parse_date(end_date_str)
    
    if parsed:
        start_date_str = parts[0].strip()
        year_match = re.search(r'\b(20\d{2})\b', start_date_str)
        if year_match:
            parsed = parsed.replace(year=int(year_match.group(1)), tzinfo=timezone.utc)
            
    return parsed


def _get_submission_deadline(hackathon) -> Optional[datetime]:
    deadline = getattr(hackathon, "submission_deadline", None)
    if not deadline:
        return _extract_end_date_from_description(getattr(hackathon, "description", None))
    # If already a datetime (or string that needs parsing)
    if isinstance(deadline, datetime):
        return deadline.replace(tzinfo=timezone.utc) if deadline.tzinfo is None else deadline
    parsed = _try_parse_date(str(deadline))
    if parsed:
        return parsed
    return _extract_end_date_from_description(getattr(hackathon, "description", None))


def _prune_hackathons(hackathons: List) -> tuple[List, int, int]:
    now = datetime.now(timezone.utc)
    active = []
    ended_count = 0
    stale_count = 0

    for h in hackathons:
        end_date = _get_submission_deadline(h)
        if end_date and end_date < now:
            ended_count += 1
            continue

        last_seen = _parse_iso_datetime(getattr(h, "last_seen_at", None))
        if last_seen:
            age_days = (now - last_seen).days
            if age_days > settings.MEMORY_RETENTION_DAYS:
                stale_count += 1
                continue

        active.append(h)

    return active, ended_count, stale_count


def load_memory_node(state: AgentState) -> AgentState:
    """
    Node: Load hackathons from persistent memory for recommendation runs.
    """
    logger.info("--- Node: Load Memory ---")

    memory_system = _memory()
    hackathons = memory_system.load_all()
    hackathons = _dedupe_hackathons(hackathons)

    active_hackathons, ended_count, stale_count = _prune_hackathons(hackathons)
    if ended_count or stale_count:
        memory_system.replace_all(active_hackathons)

    return {
        "hackathons": active_hackathons,
        "messages": [
            f"Loaded {len(active_hackathons)} hackathons from memory (skipped {ended_count} ended, {stale_count} stale)."
        ],
        "user_profile": state.get("user_profile"),
        "from_cache": True,
    }


def scraper_node(state: AgentState) -> AgentState:
    """
    Node 1: Discovery.
    Executes all scrapers and returns raw data to the state.
    """
    logger.info("--- Node: Scraper ---")

    memory_system = _memory()
    cache_meta = _cache()
    if cache_meta.is_fresh(CACHE_KEY, settings.SCRAPE_CACHE_TTL_HOURS) and memory_system.has_items():
        cached = memory_system.load_all()
        cached = _dedupe_hackathons(cached)
        active_hackathons, ended_count, stale_count = _prune_hackathons(cached)
        if ended_count or stale_count:
            memory_system.replace_all(active_hackathons)

        age_minutes = cache_meta.age_minutes(CACHE_KEY)
        age_text = f"{age_minutes}m" if age_minutes is not None else "unknown"
        return {
            "hackathons": active_hackathons,
            "messages": [
                f"Using cached memory (last fetch {age_text} ago; skipped {ended_count} ended, {stale_count} stale)."
            ],
            "user_profile": state["user_profile"],
            "from_cache": True,
        }

    scrapers = [DevpostScraper(), MlhScraper(), UnstopScraper()]
    discovered = []

    for scraper in scrapers:
        try:
            results = scraper.fetch()
            discovered.extend(results)
        except Exception as e:
            logger.error(f"Scraper {scraper.__class__.__name__} failed: {e}")

    if discovered:
        cache_meta.set_last_fetch(CACHE_KEY)

    return {
        "hackathons": discovered,
        "messages": [f"Scraping complete. Found {len(discovered)} potential events."],
        "user_profile": state["user_profile"],
        "from_cache": False,
    }


def memory_filter_node(state: AgentState) -> AgentState:
    """
    Node 2: Memory & Deduplication.
    Filters out already seen hackathons using the persistent memory layer.
    Persists new hackathons after filtering.
    """
    logger.info("--- Node: Memory Filter ---")

    if state.get("from_cache"):
        return {
            "hackathons": state.get("hackathons", []),
            "messages": ["Cache hit: skipping memory filter."],
            "user_profile": state.get("user_profile"),
            "from_cache": True,
        }

    memory_system = _memory()
    known_hackathons = memory_system.load_all()
    known_urls = {str(h.url) for h in known_hackathons}

    new_hackathons = [h for h in state["hackathons"] if str(h.url) not in known_urls]

    embedded_count = _attach_embeddings(state["hackathons"])

    for hackathon in state["hackathons"]:
        try:
            memory_system.upsert(hackathon)
        except Exception as e:
            logger.error(f"Failed to persist hackathon {hackathon.name} to memory: {e}")

    all_hackathons = memory_system.load_all()
    all_hackathons = _dedupe_hackathons(all_hackathons)
    active_hackathons, ended_count, stale_count = _prune_hackathons(all_hackathons)
    if ended_count or stale_count:
        memory_system.replace_all(active_hackathons)

    return {
        "hackathons": new_hackathons,
        "messages": [
            f"Filtered out {len(state['hackathons']) - len(new_hackathons)} duplicates. "
            f"{len(new_hackathons)} are new. Pruned {ended_count} ended, {stale_count} stale. "
            f"Embeddings computed for {embedded_count}."
        ],
        "user_profile": state["user_profile"],
        "from_cache": False,
    }


def reasoning_node(state: AgentState) -> AgentState:
    """
    Node 3: Personalized Hybrid Ranking (TF-IDF + Embeddings).
    """
    user_profile = state.get("user_profile")

    if not state.get("hackathons"):
        logger.info("--- No hackathons to score. Skipping reasoning. ---")
        return {
            "hackathons": [],
            "messages": ["No hackathons available for reasoning."],
            "user_profile": user_profile,
        }

    if user_profile:
        try:
            scored_hackathons = apply_hybrid_ranking(user_profile, state["hackathons"])
            return {
                "hackathons": scored_hackathons,
                "messages": [f"Hybrid ranking complete for {len(scored_hackathons)} items."],
                "user_profile": state.get("user_profile"),
            }
        except Exception as e:
            logger.error(f"Hybrid ranking failed: {e}. Falling back to generic scoring.")
            return _generic_fallback(state)

    return _generic_fallback(state)


def _generic_fallback(state: AgentState) -> dict:
    """Helper function for generic scoring.

    NOTE: The project no longer includes a rule-based heuristic scorer.
    This fallback preserves any existing score attributes on hackathon
    objects and ensures downstream nodes handle missing scores safely.
    """
    logger.info("--- No Profile or LLM Error. No heuristic fallback configured ---")
    scored_hackathons = []
    for h in state["hackathons"]:
        # Preserve any pre-computed score, otherwise default to 0.0
        h.relevance_score = getattr(h, "relevance_score", 0.0)
        scored_hackathons.append(h)

    return {
        "hackathons": scored_hackathons,
        "messages": ["No profile: leaving raw scores (no heuristic fallback)."],
        "user_profile": state.get("user_profile"),
    }


def ranker_node(state: AgentState) -> AgentState:
    """
    Node 4: Ranking.
    Sorts and selects the top N recommendations.
    """
    logger.info("--- Node: Ranker ---")

    hackathons = state.get("hackathons", [])
    logger.info(f"Ranker received {len(hackathons)} hackathons to rank")

    if not hackathons:
        logger.warning("No hackathons to rank!")
        return {
            "recommendations": [],
            "messages": ["No hackathons to rank."],
        }

    sorted_hacks = sorted(hackathons, key=lambda x: getattr(x, "relevance_score", 0.0), reverse=True)

    top_n = sorted_hacks[:settings.RANKER_TOP_N]
    logger.info(f"Selected top {len(top_n)} recommendations")

    return {
        "recommendations": top_n,
        "messages": [f"Top {len(top_n)} recommendations ready."],
    }


def selection_explanation_node(state: AgentState) -> AgentState:
    """
    Node 5: Selection / Explanation (Deterministic).
    Converts ranked hackathons into explicit recommendations with actions and explanations.
    """
    logger.info("--- Node: Selection / Explanation ---")

    ranked_hacks = state.get("recommendations", [])
    user_profile = state.get("user_profile")

    if not ranked_hacks:
        return {
            "final_recommendations": [],
            "messages": ["No recommendations generated: No hackathons found in ranker."],
        }

    if not user_profile:
        logger.warning("No user profile found in state.")

    final_recs = []
    today = datetime.now(timezone.utc)
    top_k = settings.SELECTION_TOP_K

    seen_names = set()

    for h in ranked_hacks:
        deadline = _get_submission_deadline(h)
        days_remaining = float('inf')
        is_near_deadline = False

        URGENCY_THRESHOLD_DAYS = 7
        SCORE_HIGH = 0.75
        SCORE_LOW = 0.4

        if deadline and isinstance(deadline, datetime):
            delta = deadline - today
            days_remaining = delta.days
            if days_remaining >= 0 and days_remaining <= URGENCY_THRESHOLD_DAYS:
                is_near_deadline = True
            if days_remaining < 0:
                continue

        score = h.relevance_score if hasattr(h, 'relevance_score') else 0.0

        confidence = score
        if is_near_deadline and score > 0.5:
            confidence = min(score + 0.1, 1.0)

        action: Literal["apply_now", "watch", "ignore"] = "ignore"

        if confidence >= SCORE_HIGH:
            action = "apply_now" if is_near_deadline else "watch"
        elif confidence <= SCORE_LOW:
            action = "ignore"
        else:
            action = "watch"

        reasons_parts = []
        search_text = f"{h.name} {' '.join(h.tags)} {h.description}".lower()

        if user_profile:
            matches = []
            for tech in user_profile.tech_stack:
                if tech.lower() in search_text:
                    matches.append(tech)
            for domain in user_profile.domains:
                if domain.lower() in search_text:
                    matches.append(domain)

            if matches:
                unique_matches = list(set(matches))[:3]
                reasons_parts.append(f"Match for your {', '.join(unique_matches)} background")
            else:
                reasons_parts.append("General interest")
        else:
            reasons_parts.append("Generic match")

        mode = getattr(h, 'location_mode', 'Unknown')
        if 'online' in str(mode).lower():
            reasons_parts.append("online event")

        if days_remaining != float('inf'):
            reasons_parts.append(f"deadline in {days_remaining} days")

        tfidf = getattr(h, "tfidf_score", 0.0)
        embed = getattr(h, "embedding_score", 0.0)
        prize = getattr(h, "prize_score", 0.0)
        pop = getattr(h, "popularity_score", 0.0)
        urgency = getattr(h, "urgency_score", 0.0)
        competition = getattr(h, "competition_score", 0.0)
        
        breakdown = (
            f" [Scores: TFIDF={tfidf:.2f}, Embed={embed:.2f}, "
            f"Prize={prize:.2f}, Pop={pop:.2f}, Urgency={urgency:.2f}, Comp={competition:.2f}]"
        )

        reason_str = ". ".join(reasons_parts) + "." + breakdown

        if h.name in seen_names:
            continue

        rec = Recommendation(
            hackathon_name=h.name,
            url=str(h.url),
            confidence=round(confidence, 2),
            reason=reason_str,
            suggested_action=action,
        )
        seen_names.add(h.name)
        final_recs.append(rec)

    return {
        "final_recommendations": final_recs[:top_k],
        "messages": [f"Processed {len(final_recs[:top_k])} recommendations."],
    }



