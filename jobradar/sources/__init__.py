"""Each source module has a fetch() function that returns a list of Job."""
from __future__ import annotations

from datetime import datetime, timezone

import requests

HEADERS = {"User-Agent": "job-radar/1.0 (personal job alert script)"}
TIMEOUT = 30


def get_json(url: str, params: dict | None = None):
    resp = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT)
    resp.raise_for_status()
    return resp.json()


def parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def from_unix(value: float | int | None, millis: bool = False) -> datetime | None:
    if not value:
        return None
    return datetime.fromtimestamp(value / 1000 if millis else value, tz=timezone.utc)
