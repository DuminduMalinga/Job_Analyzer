"""Arbeitnow: free job board API, no key. Mostly Europe, so only remote jobs are kept."""
from __future__ import annotations

from ..models import Job, clean_html
from . import from_unix, get_json

URL = "https://www.arbeitnow.com/api/job-board-api"


def fetch(pages: int = 2) -> list[Job]:
    jobs = []
    for page in range(1, pages + 1):
        data = get_json(URL, {"page": page})
        for item in data.get("data", []):
            if not item.get("remote"):
                continue
            jobs.append(Job(
                source="arbeitnow",
                source_id=item["slug"],
                title=item.get("title", ""),
                company=item.get("company_name", ""),
                url=item.get("url", ""),
                description=clean_html(item.get("description")),
                location=f"Remote ({item.get('location') or 'unspecified'})",
                posted_at=from_unix(item.get("created_at")),
                tags=list(item.get("tags") or []) + list(item.get("job_types") or []),
            ))
        if not data.get("links", {}).get("next"):
            break
    return jobs
