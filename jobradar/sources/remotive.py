"""Remotive: remote software jobs. Free, no key.

Remotive asks that the API is called only a few times a day, so main.py
only runs this source about every 6 hours.
"""
from __future__ import annotations

from ..models import Job, clean_html
from . import get_json, parse_iso

URL = "https://remotive.com/api/remote-jobs"


def fetch() -> list[Job]:
    data = get_json(URL, {"category": "software-dev"})
    jobs = []
    for item in data.get("jobs", []):
        location = item.get("candidate_required_location") or "Remote"
        jobs.append(Job(
            source="remotive",
            source_id=str(item["id"]),
            title=item.get("title", ""),
            company=item.get("company_name", ""),
            url=item.get("url", ""),
            description=clean_html(item.get("description")),
            location=f"Remote ({location})",
            posted_at=parse_iso(item.get("publication_date")),
            tags=list(item.get("tags") or []),
        ))
    return jobs
