"""Tracker for cataloging organizers and determining reputation tiers."""

import logging
from datetime import datetime, timezone
from sqlalchemy import select, func
from src.memory import Organizer, HackathonRecord

logger = logging.getLogger(__name__)


def update_organizer_reputation(session, organizer_name: str, platform: str, url: str = None):
    """Upsert organizer metadata and compute reputation tier."""
    if not organizer_name:
        return

    now = datetime.now(timezone.utc)
    
    # Try loading existing organizer
    stmt = select(Organizer).where(Organizer.name == organizer_name)
    organizer = session.execute(stmt).scalar_one_or_none()

    # Query statistics from hackathons table
    stats_stmt = select(
        func.count(HackathonRecord.url),
        func.avg(HackathonRecord.prize_value)
    ).where(HackathonRecord.organizer_name == organizer_name)
    
    res = session.execute(stats_stmt).first()
    hackathon_count = res[0] if res and res[0] is not None else 0
    avg_prize = res[1] if res and res[1] is not None else 0.0

    # Determine reputation tier
    if hackathon_count >= 5 and avg_prize >= 50000.0:
        reputation_tier = "top-tier"
    elif hackathon_count >= 3 and avg_prize >= 5000.0:
        reputation_tier = "established"
    elif hackathon_count > 0:
        reputation_tier = "new"
    else:
        reputation_tier = "unknown"

    if organizer:
        organizer.hackathon_count = hackathon_count
        organizer.avg_prize_value = avg_prize
        organizer.reputation_tier = reputation_tier
        organizer.updated_at = now
        if url:
            organizer.url = url
    else:
        organizer = Organizer(
            name=organizer_name,
            platform=platform,
            url=url,
            hackathon_count=hackathon_count,
            avg_prize_value=avg_prize,
            reputation_tier=reputation_tier,
            first_seen_at=now,
            updated_at=now
        )
        session.add(organizer)
