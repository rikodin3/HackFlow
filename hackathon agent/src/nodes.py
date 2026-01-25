"""Graph Nodes. These are the "workers" in the agent system."""

import logging
from datetime import datetime
from typing import List, Literal

from pydantic import BaseModel, Field

from src.state import AgentState
from src.schemas import Hackathon
from src.scrapers import DevpostScraper, MlhScraper, UnstopScraper
from src.scoring import score_hackathon
from src.memory import Memory
from langchain_groq import ChatGroq
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
# src.schemas import repeated in original prompt, keeping as is
from src.schemas import Hackathon , Recommendation

logger = logging.getLogger(__name__)

# Initialize Memory (Singleton for simplicity)
memory_system = Memory()

def scraper_node(state: AgentState) -> AgentState:
    """
    Node 1: Discovery.
    Executes all scrapers and returns raw data to the state.
    Also persists all scraped hackathons to memory.json.
    """
    logger.info("--- Node: Scraper ---")
    
    scrapers = [DevpostScraper(), MlhScraper(), UnstopScraper()]
    discovered = []
    
    for scraper in scrapers:
        try:
            results = scraper.fetch()
            discovered.extend(results)
        except Exception as e:
            logger.error(f"Scraper {scraper.__class__.__name__} failed: {e}")
    
    # Persist scraped hackathons to memory.json
    for hackathon in discovered:
        try:
            memory_system.add(hackathon)
        except Exception as e:
            logger.error(f"Failed to persist hackathon {hackathon.name} to memory: {e}")
            
    return {
        "hackathons": discovered,
        "messages": [f"Scraping complete. Found {len(discovered)} potential events. Persisted to memory."],
        "user_profile": state["user_profile"]
    }


def memory_filter_node(state: AgentState) -> AgentState:
    """
    Node 2: Memory & Deduplication.
    Filters out already seen hackathons using the persistent memory layer.
    (Read-only: Does NOT persist new hackathons back to memory.json)
    """
    logger.info("--- Node: Memory Filter ---")
    
    # Load known URLs from memory (read-only access)
    known_hackathons = memory_system.load_all()
    known_urls = {str(h.url) for h in known_hackathons}
    
    new_hackathons = [h for h in state["hackathons"] if str(h.url) not in known_urls]
    
    # NOTE: Not persisting new ones - memory.json is read-only
    # Removed: for h in new_hackathons: memory_system.add(h)
        
    # For the next step, we usually want to process the *current batch* 
    # Here we replace the state list with only the new unique ones
    return {
        "hackathons": new_hackathons,
        "messages": [f"Filtered out {len(state['hackathons']) - len(new_hackathons)} duplicates. {len(new_hackathons)} are new."],
        "user_profile": state["user_profile"]
    }

# Initialize the LLM (Requires OPENAI_API_KEY env var)
llm = ChatGroq(
    model="llama-3.3-70b-versatile",
    temperature=0.3,
)


def reasoning_node(state: AgentState) -> AgentState:
    """
    Node 3: Personalized LLM Reasoning (Batched).
    Sends ALL hackathons in one API call for efficiency.
    """
    user_profile = state.get("user_profile")
    
    # --- SCENARIO A: User Profile Exists (Use LLM - BATCH MODE) ---
    if user_profile:
        logger.info(f"--- Using Groq LLM (Batching {len(state['hackathons'])} items) ---")
        
        # 1. Prepare the User Context
        user_context = f"""
        USER PROFILE:
        - Skill Level: {user_profile.skill_level}
        - Tech Stack: {', '.join(user_profile.tech_stack)}
        - Domains: {', '.join(user_profile.domains)}
        - Goals: {', '.join(user_profile.goals)}
        - Availability: {user_profile.availability_mode}
        """

        # 2. Prepare the Hackathon List (The Bulk Data)
        # We create a numbered list: "1. Name...", "2. Name..."
        hackathon_list_text = ""
        for i, h in enumerate(state["hackathons"]):
            hackathon_list_text += (
                f"{i+1}. Name: {h.name}\n"
                f"   Tags: {', '.join(h.tags)}\n"
                f"   Description: {(h.description or 'No description')[:100]}...\n\n"
            )

        # 3. The Batch Prompt
        prompt = ChatPromptTemplate.from_messages([
            ("system", """You are a hackathon scout. Rate the relevance of the following list of hackathons for the SPECIFIC user described. 
IMPORTANT: Give DIFFERENT scores to different hackathons based on how well they match the user's skills, domains, and goals.
Do NOT give all hackathons the same score.
Return a single JSON object where keys are the item NUMBERS ('1', '2', '3'...) and values are the relevance score (float 0.0-1.0).
Example format: {"1": 0.85, "2": 0.45, "3": 0.92}"""),
            ("human", "{user_context}\n\nHACKATHONS TO RATE:\n{hackathon_list}")
        ])
        
        chain = prompt | llm | JsonOutputParser()

        try:
            # 4. INVOKE ONCE (The Optimization)
            scores_map = chain.invoke({
                "user_context": user_context,
                "hackathon_list": hackathon_list_text
            })
            
            # 5. Map scores back to the objects
            scored_hackathons = []
            for i, h in enumerate(state["hackathons"]):
                # The keys from the LLM are strings "1", "2"
                item_key = str(i + 1)
                
                if item_key in scores_map:
                    try:
                        score_val = float(scores_map[item_key])
                        # Ensure score is in valid range
                        h.relevance_score = max(0.0, min(1.0, score_val))
                    except (ValueError, TypeError):
                        # If conversion fails, use generic scoring
                        h.relevance_score = score_hackathon(h)
                else:
                    # Fallback to generic scoring if LLM missed one
                    h.relevance_score = score_hackathon(h)
                    
                scored_hackathons.append(h)
            
            return {
                "hackathons": scored_hackathons,
                "messages": [f"Batch LLM reasoning complete for {len(scored_hackathons)} items."],
                "user_profile": state.get("user_profile")
            }

        except Exception as e:
            logger.error(f"Batch LLM failed: {e}. Falling back to generic scoring.")
            # Fallback to generic if the big prompt fails
            return _generic_fallback(state)

    # --- SCENARIO B: No Profile (Use Generic Rules) ---
    else:
        return _generic_fallback(state)

def _generic_fallback(state: AgentState) -> dict:
    """Helper function for generic scoring."""
    logger.info("--- No Profile or LLM Error. Using Generic Python Scoring ---")
    scored_hackathons = []
    for h in state["hackathons"]:
        h.relevance_score = score_hackathon(h)
        scored_hackathons.append(h)
        
    return {
        "hackathons": scored_hackathons,
        "messages": ["Generic rule-based reasoning complete."],
        "user_profile": state.get("user_profile")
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
            "messages": ["No hackathons to rank."]
        }
    
    # Sort by score descending
    sorted_hacks = sorted(
        hackathons, 
        key=lambda x: x.relevance_score, 
        reverse=True
    )
    
    top_n = sorted_hacks[:5]
    logger.info(f"Selected top {len(top_n)} recommendations")
    
    return {
        "recommendations": top_n,
        "messages": [f"Top {len(top_n)} recommendations ready."]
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
        # If nothing came from the ranker, we can't do anything
        return {
            "final_recommendations": [],
            "messages": ["No recommendations generated: No hackathons found in ranker."]
        }
    
    # If no profile, we can still generate basic recommendations, just less personalized
    if not user_profile:
        logger.warning("No user profile found in state.")
        # Create a dummy profile or handle specifically? 
        # For now, we proceed but explanations will be generic.
        pass

    final_recs = []
    today = datetime.now()
    top_k = 3

    for h in ranked_hacks:
        # 1. Calculate Urgency
        deadline = getattr(h, 'deadline', None)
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

        # 2. Determine Action
        score = h.relevance_score if hasattr(h, 'relevance_score') else 0.0
        
        # Adjust confidence based on urgency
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

        # 3. Generate Explanation
        reasons_parts = []
        search_text = f"{h.name} {' '.join(h.tags)} {h.description}".lower()
        
        if user_profile:
            matches = []
            # Check Tech Stack
            for tech in user_profile.tech_stack:
                if tech.lower() in search_text:
                    matches.append(tech)
            # Check Domains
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

        # Availability/Mode
        mode = getattr(h, 'mode', 'Unknown')
        if 'online' in str(mode).lower():
            reasons_parts.append("online event")
        
        # Deadline
        if days_remaining != float('inf'):
            reasons_parts.append(f"deadline in {days_remaining} days")

        reason_str = ". ".join(reasons_parts) + "."

        rec = Recommendation(
            hackathon_name=h.name,
            url=str(h.url),
            confidence=round(confidence, 2),
            reason=reason_str,
            suggested_action=action
        )
        final_recs.append(rec)

    # FIX: Return top K items regardless of 'ignore' status so UI isn't empty
    return {
        "final_recommendations": final_recs[:top_k],
        "messages": [f"Processed {len(final_recs[:top_k])} recommendations."]
    }