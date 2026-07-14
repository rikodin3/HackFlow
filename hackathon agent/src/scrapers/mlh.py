import logging
from datetime import datetime, timezone
from typing import List
import requests
from bs4 import BeautifulSoup

from src.schemas import Hackathon
from src.scrapers.base import BaseScraper
from src.scrapers.date_utils import parse_date_range

logger = logging.getLogger(__name__)


class MlhScraper(BaseScraper):
    """Real scraper for MLH events page using BeautifulSoup."""

    def fetch(self) -> List[Hackathon]:
        hackathons = []
        year = datetime.now(timezone.utc).year
        url = f"https://mlh.io/seasons/{year}/events"
        
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        }
        
        try:
            response = requests.get(url, headers=headers, timeout=15)
            if response.status_code != 200:
                logger.warning(f"MLH scraper failed to fetch {url}: HTTP {response.status_code}. Trying fallback...")
                url = "https://mlh.io/events"
                response = requests.get(url, headers=headers, timeout=15)
                if response.status_code != 200:
                    return []

            soup = BeautifulSoup(response.text, "html.parser")
            cards = soup.select(".event-card") or soup.select(".event")
            
            for card in cards:
                try:
                    title_el = card.select_one(".event-name") or card.select_one("[itemprop='name']")
                    if not title_el:
                        continue
                    name = title_el.text.strip()

                    link_el = card.select_one("a.event-link") or card.select_one("a")
                    if not link_el or not link_el.get("href"):
                        continue
                    hack_url = link_el.get("href")
                    if not hack_url.startswith("http"):
                        hack_url = "https://mlh.io" + hack_url

                    date_el = card.select_one(".event-date") or card.select_one("[itemprop='startDate']")
                    date_str = date_el.text.strip() if date_el else ""
                    start_dt, deadline_dt = parse_date_range(date_str)

                    loc_el = card.select_one(".event-location") or card.select_one("[itemprop='location']")
                    location = loc_el.text.strip() if loc_el else "Online"
                    
                    loc_lower = location.lower()
                    if "online" in loc_lower or "virtual" in loc_lower or "remote" in loc_lower:
                        location_mode = "online"
                    else:
                        location_mode = "in-person"

                    img_el = card.select_one("img")
                    thumbnail = img_el.get("src") if img_el else None
                    if thumbnail and not thumbnail.startswith("http"):
                        thumbnail = "https://mlh.io" + thumbnail

                    tags = ["MLH", "Student"]
                    
                    hack = Hackathon(
                        name=name,
                        platform="mlh",
                        url=hack_url,
                        start_date=start_dt.isoformat() if start_dt else None,
                        submission_deadline=deadline_dt.isoformat() if deadline_dt else None,
                        location=location,
                        location_mode=location_mode,
                        tags=tags,
                        status="open" if (not deadline_dt or deadline_dt > datetime.now(timezone.utc)) else "ended",
                        prize="MLH Partner Prizes",
                        prize_value=0.0,
                        registrations_count=0,
                        organizer_name="Major League Hacking (MLH)",
                        managed_by_platform=True,
                        featured=True,
                        description=f"Official MLH hackathon: {name}.",
                        thumbnail_url=thumbnail,
                    )
                    hackathons.append(hack)
                except Exception as card_exc:
                    logger.warning(f"Error parsing MLH event card: {card_exc}")
        except Exception as e:
            logger.error(f"Failed fetching MLH events: {e}")

        logger.info(f"Fetched {len(hackathons)} MLH hackathons")
        return hackathons