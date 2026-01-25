"""Reasoning engine for scoring hackathon relevance."""

import re
import logging
from datetime import datetime
from src.schemas import Hackathon

logger = logging.getLogger(__name__)

# Example keywords representing the agent's "preference"
PREFERRED_KEYWORDS = [
    "ai", "artificial intelligence", "machine learning", "ml", 
    "python", "data", "cloud", "web3", "security", "open source"
]

def score_hackathon(hackathon: Hackathon) -> float:
    """
    Calculates a relevance score (0.0 to 1.0) based on static rules.
    
    Logic:
    1. Keyword matching (Tags/Name/Description) - weighted by keyword count
    2. Prize value estimation
    3. Tag diversity
    4. Description completeness
    """
    score = 0.0
    
    # 1. Keyword Analysis (Improved scoring)
    text_to_check = (hackathon.name + " " + " ".join(hackathon.tags) + " " + (hackathon.description or "")).lower()
    
    keyword_hits = 0
    for kw in PREFERRED_KEYWORDS:
        if kw in text_to_check:
            keyword_hits += 1
    
    # Better distribution: Each keyword hit contributes more
    # 0 keywords = 0.0, 1 keyword = 0.2, 2 keywords = 0.4, 3+ keywords = 0.7
    if keyword_hits == 0:
        keyword_score = 0.0
    elif keyword_hits == 1:
        keyword_score = 0.25
    elif keyword_hits == 2:
        keyword_score = 0.5
    else:  # 3+
        keyword_score = 0.7
    
    score += keyword_score
    
    # 2. Prize Analysis (Improved heuristic)
    if hackathon.prize:
        # Extract numbers
        numbers = re.findall(r'\d+', hackathon.prize.replace(",", ""))
        if numbers:
            max_prize = max(int(n) for n in numbers)
            if max_prize > 10000:
                score += 0.25
            elif max_prize > 1000:
                score += 0.15
            elif max_prize > 100:
                score += 0.08
            else:
                score += 0.02
    
    # 3. Tag diversity and count
    tag_count = len(hackathon.tags)
    if tag_count >= 5:
        score += 0.1
    elif tag_count >= 3:
        score += 0.05
    
    # 4. Description completeness
    if hackathon.description and len(hackathon.description) > 100:
        score += 0.05

    # Ensure score is clamped
    return round(min(score, 1.0), 4)