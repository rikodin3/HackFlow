"""Entry point for the LangGraph-based Multi-Agent System (Agent 1 Only)."""

import logging
import sys
import json
import os

# Phase 1 Imports (Discovery Agent)
from src.graph import build_graph
from src.state import AgentState
from src.user_memory import UserMemory


# Setup Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)


def print_results(state: AgentState):
    """Visualize Agent 1 (Discovery) output."""
    print("\n" + "=" * 80)
    print(f"{'AGENT 1: DISCOVERY REPORT':^80}")
    print("=" * 80)
    
    final_recs = state.get('final_recommendations', [])
    
    print(f"Total Processed: {len(state.get('hackathons', []))}")
    print(f"Final Recommendations: {len(final_recs)}")
    
    print("\n--- Agent Reasoning Log ---")
    # Print only last few messages to avoid clutter
    for msg in state['messages'][-5:]:
        print(f"• {msg}")

    print("\n--- Recommended Actions ---")
    if not final_recs:
        print("No specific recommendations generated based on the current criteria.")
    else:
        for rec in final_recs:
            # Access fields based on the Recommendation schema
            # rec.suggested_action is a Literal
            print(f"[{rec.suggested_action.upper()}] {rec.hackathon_name}")
            print(f"   Confidence: {rec.confidence:.0%}")
            print(f"   Reason: {rec.reason}")
            print("-" * 40)
            
    print("=" * 80 + "\n")


def main():
    # =====================================================
    # PHASE 1: DISCOVERY (Agent 1)
    # =====================================================
    
    # 1. Initialize Agent 1
    agent = build_graph()
    user_mem = UserMemory()
    
    # 2. Load User Profile
    # Ensure this file exists, otherwise UserMemory creates a dummy or returns None
    profile = user_mem.get_user_profile()
    
    if profile:
        # Save to data/user_profile.json explicitly
        os.makedirs("data", exist_ok=True)
        with open("data/user_profile.json", "w", encoding="utf-8") as f:
            # Assuming profile has model_dump() or is a dict
            if hasattr(profile, 'model_dump'):
                json.dump(profile.model_dump(), f, indent=2)
            else:
                json.dump(profile, f, indent=2)
        print(f"👤 User Profile Loaded: {profile.tech_stack}")
    else:
        print("⚠️  No user profile found. Running in generic mode.")

    # 3. Define Initial State for Agent 1
    initial_state: AgentState = {
        "hackathons": [],
        "messages": [],
        "recommendations": [],
        "final_recommendations": [],
        "user_profile": profile
    }

    print("🚀 Starting Agent 1 (Discovery)...")
    
    # 4. Invoke Agent 1
    # This runs: scraper -> memory_filter -> reasoning -> ranker -> selection
    final_state = agent.invoke(initial_state)

    # 5. Display Results
    print_results(final_state)


if __name__ == "__main__":
    main()