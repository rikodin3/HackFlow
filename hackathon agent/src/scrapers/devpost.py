import logging
from typing import List
import requests

from src.schemas import Hackathon

logger = logging.getLogger(__name__)


class DevpostScraper:
    BASE_URL = "https://devpost.com/api/hackathons"

    def fetch(self) -> List[Hackathon]:
        hackathons = []

        headers = {
            "User-Agent": "Mozilla/5.0",
            "Accept": "application/json",
        }

        params = {
            "status": "open",
            "per_page": 50,
        }

        try:
            page = 1
            while True:
                params["page"] = page

                response = requests.get(
                    self.BASE_URL,
                    headers=headers,
                    params=params,
                    timeout=10,
                )
                response.raise_for_status()

                data = response.json()
                items = data.get("hackathons", [])

                if not items:
                    break

                for item in items:
                    try:
                        hackathons.append(
                            Hackathon(
                                name=item.get("title"),
                                platform="devpost",
                                url=item.get("url"),
                                description=item.get("submission_period_dates", ""),
                                tags=[t["name"] for t in item.get("themes", [])],
                            )
                        )
                    except Exception as e:
                        logger.warning(f"Failed to parse hackathon: {e}")

                page += 1

        except requests.RequestException as e:
            logger.error(f"Devpost API request failed: {e}")

        logger.info(f"Fetched {len(hackathons)} Devpost hackathons")
        return hackathons
