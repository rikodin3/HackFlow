import logging
import time
from datetime import datetime, timezone
from typing import List, Optional
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from src.schemas import Hackathon
from src.scrapers.base import BaseScraper
from src.scrapers.date_utils import parse_flexible_date

logger = logging.getLogger(__name__)


class UnstopScraper(BaseScraper):
    """Real scraper for Unstop platform using their search API endpoint."""

    BASE_URL = "https://unstop.com/api/public/opportunity/search-new"

    def _build_session(self) -> requests.Session:
        session = requests.Session()
        retries = Retry(
            total=3,
            backoff_factor=1.0,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET"],
        )
        session.mount("https://", HTTPAdapter(max_retries=retries))
        session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "application/json",
        })
        return session

    def fetch(self) -> List[Hackathon]:
        session = self._build_session()
        hackathons: List[Hackathon] = []
        seen_urls = set()
        page = 1
        max_pages = 5

        while page <= max_pages:
            params = {
                "opportunity": "hackathons",
                "page": page,
                "per_page": 50,
            }
            logger.info(f"Unstop: Fetching page {page}")
            try:
                response = session.get(self.BASE_URL, params=params, timeout=15)
                if response.status_code != 200:
                    logger.warning(f"Unstop API returned status {response.status_code} on page {page}")
                    break

                data = response.json()
                opps = data.get("data", {}).get("data", [])
                if not opps:
                    break

                for opp in opps:
                    try:
                        url = opp.get("seo_url") or opp.get("short_url")
                        if not url:
                            continue
                        if url in seen_urls:
                            continue

                        # Parse cash prize
                        cash_val = 0.0
                        currency_code = "INR"
                        prizes_list = opp.get("prizes", [])
                        if prizes_list:
                            for p in prizes_list:
                                if p.get("cash"):
                                    cash_val += float(p["cash"])
                                    if "rupee" not in p.get("currency", "fa-rupee").lower():
                                        currency_code = "USD"
                        
                        prize_str = f"{currency_code} {cash_val:,.2f}" if cash_val > 0 else "Certificate & Perks"

                        # Extract tags
                        tags = ["Unstop"]
                        skills = opp.get("required_skills", [])
                        if skills:
                            tags.extend([s.get("skill") for s in skills if s.get("skill")])
                        funcs = opp.get("workfunction", [])
                        if funcs:
                            tags.extend([f.get("name") for f in funcs if f.get("name")])
                        tags = list(set(tags))

                        # Dates
                        start_dt = parse_flexible_date(opp.get("start_date"))
                        deadline_dt = parse_flexible_date(opp.get("end_date"))
                        
                        duration_days = None
                        if start_dt and deadline_dt:
                            duration_days = (deadline_dt - start_dt).days

                        # Organizer
                        org_name = opp.get("organisation", {}).get("name", "Unstop Host")
                        org_pub_url = opp.get("organisation", {}).get("public_url")
                        org_url = f"https://unstop.com/{org_pub_url}" if org_pub_url else None

                        # Location & Mode
                        loc = opp.get("region", "online")
                        loc_lower = loc.lower()
                        if "online" in loc_lower or "virtual" in loc_lower:
                            location_mode = "online"
                        elif "hybrid" in loc_lower:
                            location_mode = "hybrid"
                        else:
                            location_mode = "in-person"

                        # Eligibility rules
                        eligibility = []
                        filters_list = opp.get("filters", [])
                        if filters_list:
                            eligibility = [f.get("name") for f in filters_list if f.get("type") == "eligible"]

                        desc = ""
                        seo = opp.get("seo_details", [])
                        if seo and seo[0].get("description"):
                            desc = seo[0]["description"]

                        hack = Hackathon(
                            name=opp.get("title"),
                            platform="unstop",
                            url=url,
                            start_date=start_dt.isoformat() if start_dt else None,
                            submission_deadline=deadline_dt.isoformat() if deadline_dt else None,
                            duration_days=duration_days,
                            location=loc,
                            location_mode=location_mode,
                            tags=tags,
                            status="open" if (not deadline_dt or deadline_dt > datetime.now(timezone.utc)) else "ended",
                            prize=prize_str,
                            prize_value=cash_val,
                            prize_currency=currency_code,
                            registrations_count=opp.get("registerCount", 0),
                            organizer_name=org_name,
                            organizer_url=org_url,
                            managed_by_platform=False,
                            featured=bool(opp.get("featured", False)),
                            description=desc,
                            thumbnail_url=opp.get("logoUrl2"),
                            eligibility_rules=eligibility,
                            time_left_text=opp.get("regnRequirements", {}).get("remain_days"),
                        )
                        hackathons.append(hack)
                        seen_urls.add(url)
                    except Exception as item_exc:
                        logger.warning(f"Error parsing Unstop opportunity item: {item_exc}")

            except Exception as e:
                logger.error(f"Failed fetching Unstop page {page}: {e}")
                break

            page += 1
            time.sleep(0.5)

        logger.info(f"Fetched {len(hackathons)} Unstop hackathons")
        return hackathons