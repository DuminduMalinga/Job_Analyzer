"""Rooster (rooster.jobs): Sri Lankan job board with full text descriptions.

Uses the same search API the rooster.jobs website calls.
"""
from __future__ import annotations

import requests

from ..models import Job
from . import HEADERS, TIMEOUT, parse_iso

URL = "https://api.rooster.jobs/jobSearch/jobs/search"


def fetch(pages: int = 4, per_page: int = 50) -> list[Job]:
    jobs = []
    for page in range(1, pages + 1):
        resp = requests.post(
            URL,
            json={"query": [], "limit": per_page, "page": page, "filters": {}},
            headers={**HEADERS, "Origin": "https://rooster.jobs"},
            timeout=TIMEOUT,
        )
        resp.raise_for_status()
        items = (resp.json().get("body") or {}).get("data") or []
        for item in items:
            location = item.get("location") or ""
            if item.get("remote"):
                location = f"Remote ({location})" if location else "Remote"
            company = item.get("subsidiary_company_name") or item.get("company_name") or ""
            jobs.append(Job(
                source="rooster",
                source_id=str(item["id"]),
                title=item.get("title", ""),
                company=company,
                url=f"https://rooster.jobs/jobs/{item['id']}",
                description=item.get("description") or "",
                location=location,
                posted_at=parse_iso((item.get("created_at") or "").replace(" ", "T")),
                tags=[t for t in [item.get("job_type"), item.get("class"), item.get("subclass")] if t]
                     + list(item.get("tags") or []),
            ))
        if not items:  # pages often hold a few less than per_page, so only stop when empty
            break
    return jobs
