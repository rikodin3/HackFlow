import logging
import time
from typing import List, Optional
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from src.schemas import Hackathon
from src.scrapers.base import BaseScraper
from src.scrapers.date_utils import parse_date_range, parse_relative_time
from src.scrapers.devpost_response import DevpostAPIHackathon, Theme
from src.scrapers.metrics import ScrapeMetrics

logger = logging.getLogger(__name__)


class DevpostScraper(BaseScraper):
    BASE_URL = "https://devpost.com/api/hackathons"

    def _build_session(self) -> requests.Session:
        session = requests.Session()
        retries = Retry(
            total=4,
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
        metrics = ScrapeMetrics(platform="devpost")
        seen_urls = set()
        all_hackathons: List[Hackathon] = []

        # We execute discovery across multiple sort order queries and statuses to maximize coverage
        sort_orders = ["", "submission-date", "newest", "prize-amount"]
        statuses = ["open", "upcoming"]

        for status in statuses:
            for sort in sort_orders:
                params = {
                    "status": status,
                    "per_page": 50,
                }
                if sort:
                    params["order_by"] = sort

                logger.info(f"Devpost: Fetching with status={status}, sort={sort or 'default'}")
                page_hackathons = self._fetch_pages(session, params, metrics, seen_urls, status)
                all_hackathons.extend(page_hackathons)
                
                # Small rate-limit respect delay
                time.sleep(0.5)

        # Log metrics report
        metrics.log_report()
        return all_hackathons

    def _fetch_pages(
        self,
        session: requests.Session,
        base_params: dict,
        metrics: ScrapeMetrics,
        seen_urls: set,
        status: str
    ) -> List[Hackathon]:
        hackathons = []
        page = 1
        max_pages = 10  # Max 10 pages per sort order (up to 500 results per configuration)

        while page <= max_pages:
            params = dict(base_params)
            params["page"] = page
            metrics.pages_fetched += 1

            start_time = time.time()
            try:
                response = session.get(
                    self.BASE_URL,
                    params=params,
                    timeout=15,
                )
                duration = time.time() - start_time
                metrics.response_times.append(duration)

                if response.status_code != 200:
                    metrics.errors.append(f"HTTP {response.status_code} on page {page}")
                    break

                # Ensure it is JSON
                content_type = response.headers.get("Content-Type", "")
                if "application/json" not in content_type:
                    metrics.errors.append(f"Non-JSON response (HTML block/WAF?) on page {page}")
                    break

                data = response.json()
                items = data.get("hackathons", [])
                if not items:
                    break

                metrics.items_found += len(items)

                for item in items:
                    try:
                        # Validate structure with Pydantic
                        validated = DevpostAPIHackathon.model_validate(item)
                        
                        if validated.url in seen_urls:
                            continue

                        # Extract details
                        prize_str = validated.prize_amount or "0"
                        numeric_prize = self._parse_numeric_prize(prize_str, metrics)
                        
                        # Date parsing
                        start_date_dt, deadline_dt = parse_date_range(validated.submission_period_dates)
                        
                        # Fallback for deadline using time_left_to_submission
                        if not deadline_dt and validated.time_left_to_submission:
                            deadline_dt = parse_relative_time(validated.time_left_to_submission)
                            
                        # Compute duration days
                        duration_days = None
                        if start_date_dt and deadline_dt:
                            duration_days = (deadline_dt - start_date_dt).days

                        # Deriving location mode
                        location_mode = self._derive_location_mode(validated.location)

                        # Check for expected fields presence for health metrics
                        self._track_field_presence(validated, deadline_dt, metrics)

                        hack = Hackathon(
                            name=validated.title,
                            platform="devpost",
                            url=validated.url,
                            start_date=start_date_dt.isoformat() if start_date_dt else None,
                            submission_deadline=deadline_dt.isoformat() if deadline_dt else None,
                            duration_days=duration_days,
                            location=validated.location,
                            location_mode=location_mode,
                            tags=[t.name for t in validated.themes],
                            status=status,
                            prize=prize_str,
                            prize_value=numeric_prize,
                            registrations_count=validated.registrations_count,
                            organizer_name=validated.organization_name,
                            organizer_url=None, # Devpost doesn't expose organization url directly in search API
                            managed_by_platform=validated.managed_by_devpost_badge,
                            featured=validated.featured,
                            description=validated.tagline or validated.description or "",
                            thumbnail_url=validated.thumbnail_url or validated.photo,
                            eligibility_rules=validated.eligibility_requirements,
                            time_left_text=validated.time_left_to_submission,
                        )
                        
                        hackathons.append(hack)
                        seen_urls.add(validated.url)
                        metrics.items_parsed += 1

                    except Exception as parse_exc:
                        metrics.items_failed += 1
                        metrics.errors.append(f"Failed parsing item URL {item.get('url')}: {parse_exc}")

            except requests.RequestException as e:
                metrics.errors.append(f"Network error on page {page}: {e}")
                # Don't fail the whole scrape on one network timeout; yield what we got
                break

            page += 1

        return hackathons

    def _parse_numeric_prize(self, prize_str: str, metrics: ScrapeMetrics) -> float:
        import re
        try:
            # Strip HTML tags
            clean = re.sub(r'<[^>]*>', '', prize_str)
            # Find numeric sequence after removing currency formatting commas
            # Support multiple currencies ($, €, £, ₹, ¥)
            clean = clean.replace(',', '')
            match = re.search(r'[\d\.]+', clean)
            if match:
                return float(match.group())
        except Exception as e:
            metrics.errors.append(f"Failed parsing prize string '{prize_str}': {e}")
        return 0.0

    def _derive_location_mode(self, location: Optional[str]) -> str:
        if not location:
            return "online"
        loc_lower = location.lower()
        if "online" in loc_lower or "virtual" in loc_lower or "remote" in loc_lower:
            return "online"
        if "hybrid" in loc_lower:
            return "hybrid"
        return "in-person"

    def _track_field_presence(self, validated: DevpostAPIHackathon, deadline: Optional[object], metrics: ScrapeMetrics):
        fields = {
            "prize_value": validated.prize_amount,
            "registrations_count": validated.registrations_count,
            "submission_deadline": deadline,
            "organizer_name": validated.organization_name,
        }
        for name, val in fields.items():
            if val is None or val == 0 or val == "":
                metrics.missing_fields[name] = metrics.missing_fields.get(name, 0) + 1

