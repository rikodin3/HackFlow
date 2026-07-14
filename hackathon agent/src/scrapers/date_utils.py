"""Robust date parsing utilities for hackathon scrapers."""

import re
from datetime import datetime, timezone, timedelta
from typing import Optional, Tuple

# Patterns for relative times like "about 1 month left" or "4 days left"
RELATIVE_PATTERNS = [
    (r"about (\d+) months? left",   lambda m: timedelta(days=int(m.group(1)) * 30)),
    (r"(\d+) months? left",         lambda m: timedelta(days=int(m.group(1)) * 30)),
    (r"about (\d+) weeks? left",    lambda m: timedelta(weeks=int(m.group(1)))),
    (r"(\d+) weeks? left",          lambda m: timedelta(weeks=int(m.group(1)))),
    (r"about (\d+) days? left",     lambda m: timedelta(days=int(m.group(1)))),
    (r"(\d+) days? left",           lambda m: timedelta(days=int(m.group(1)))),
    (r"about (\d+) hours? left",    lambda m: timedelta(hours=int(m.group(1)))),
    (r"(\d+) hours? left",          lambda m: timedelta(hours=int(m.group(1)))),
]


def parse_relative_time(text: str, reference: Optional[datetime] = None) -> Optional[datetime]:
    """Convert 'about 1 month left' → absolute datetime."""
    if not text:
        return None
    reference = reference or datetime.now(timezone.utc)
    for pattern, delta_fn in RELATIVE_PATTERNS:
        m = re.search(pattern, text, re.IGNORECASE)
        if m:
            return reference + delta_fn(m)
    return None


def parse_flexible_date(date_str: str, now_year: Optional[int] = None) -> Optional[datetime]:
    """Parse absolute date string into datetime object with UTC timezone."""
    if not date_str:
        return None
    
    date_str_clean = date_str.strip()
    now_year = now_year or datetime.now(timezone.utc).year

    # Try standard formats with year
    for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M:%SZ", "%b %d, %Y", "%B %d, %Y", "%d %b %Y", "%d %B %Y"):
        try:
            dt = datetime.strptime(date_str_clean, fmt)
            return dt.replace(tzinfo=timezone.utc)
        except ValueError:
            continue

    # Try formats without year (e.g. "May 19" or "Nov 15")
    for fmt in ("%b %d", "%B %d", "%d %b", "%d %B"):
        try:
            dt = datetime.strptime(date_str_clean, fmt)
            return dt.replace(year=now_year, tzinfo=timezone.utc)
        except ValueError:
            continue

    return None


def parse_date_range(period_str: str) -> Tuple[Optional[datetime], Optional[datetime]]:
    """Parse a range string like 'May 19 - Aug 17, 2026' into (start_date, end_date) datetimes."""
    if not period_str:
        return None, None

    # Handle dash variations: hyphen, en-dash, em-dash, and "to"
    parts = re.split(r'\s*(?:-|–|—|to)\s*', period_str.strip())
    if len(parts) < 2:
        # Try to parse as single date (maybe just submission deadline)
        dt = parse_flexible_date(period_str)
        return None, dt

    start_str = parts[0].strip()
    end_str = parts[1].strip()

    # Detect if start/end contains a year
    year_match = re.search(r'\b(20\d{2})\b', period_str)
    year = int(year_match.group(1)) if year_match else datetime.now(timezone.utc).year

    # Parse end date
    end_date = parse_flexible_date(end_str, now_year=year)
    
    # Parse start date
    start_date = parse_flexible_date(start_str, now_year=year)

    # Handle potential year overflow (e.g., Dec 28 - Jan 5)
    if start_date and end_date and end_date < start_date:
        # Start date is probably in previous year if no explicit years are present
        if not re.search(r'\b(20\d{2})\b', start_str) and not re.search(r'\b(20\d{2})\b', end_str):
            end_date = end_date.replace(year=year + 1)

    return start_date, end_date
