"""Standalone CLI script to execute recommendation updates for all active users daily."""

import sys
import os
from pathlib import Path

# Add project root to python path to resolve imports correctly
project_root = str(Path(__file__).resolve().parents[3])
if project_root not in sys.path:
    sys.path.insert(0, project_root)

import logging
from src.web.database import SessionLocal
from src.web.models import User
from src.web.routers.recommendations import run_user_recommendations

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("DailyRecommendationsTask")


def daily_run():
    logger.info("Starting scheduled daily recommendation generation...")
    db = SessionLocal()
    try:
        # Fetch all active users
        users = db.query(User).filter_by(is_deleted=False).all()
        processed_count = 0
        for user in users:
            # Only process users who completed onboarding
            if user.profile and user.profile.onboarding_complete:
                logger.info(f"Generating recommendations for User ID {user.id} ({user.email})...")
                results = run_user_recommendations(db, user)
                logger.info(f"Successfully generated {len(results)} recommendations for User ID {user.id}")
                processed_count += 1
            else:
                logger.info(f"Skipping User ID {user.id} ({user.email}) - onboarding not complete.")

        logger.info(f"Daily recommendation generation run complete. Processed {processed_count} user(s).")
    except Exception as e:
        logger.error(f"Error during daily recommendations execution: {e}", exc_info=True)
    finally:
        db.close()


if __name__ == "__main__":
    daily_run()
