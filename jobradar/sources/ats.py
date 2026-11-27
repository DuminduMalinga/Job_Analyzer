"""Company career boards hosted on Greenhouse, Lever and Workable.

These hiring systems publish each company's open jobs in a public format,
so a company's jobs can be read directly by its board name.
"""
from __future__ import annotations

import html

from ..models import Job, clean_html
from . import from_unix, get_json, parse_iso


def greenhouse(board: str) -> list[Job]:
    data = get_json(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs", {"content": "true"})
    jobs = []
    for item in data.get("jobs", []):
        jobs.append(Job(
            source="greenhouse",
            source_id=f"{board}-{item['id']}",
            title=item.get("title", ""),
            company=item.get("company_name") or board,
            url=item.get("absolute_url", ""),
            # Greenhouse escapes the HTML, so unescape before stripping tags.
            description=clean_html(html.unescape(item.get("content") or "")),
            location=(item.get("location") or {}).get("name", ""),
            posted_at=parse_iso(item.get("first_published") or item.get("updated_at")),
        ))
    return jobs


def lever(company: str) -> list[Job]:
    data = get_json(f"https://api.lever.co/v0/postings/{company}", {"mode": "json"})
    jobs = []
    for item in data:
        cats = item.get("categories") or {}
        lists = "\n".join(
            f"{lst.get('text', '')}\n{clean_html(lst.get('content'))}" for lst in item.get("lists") or []
        )
        jobs.append(Job(
            source="lever",
            source_id=f"{company}-{item['id']}",
            title=item.get("text", ""),
            company=company,
            url=item.get("hostedUrl", ""),
            description=f"{item.get('descriptionPlain') or ''}\n{lists}".strip(),
            location=cats.get("location") or item.get("workplaceType") or "",
            posted_at=from_unix(item.get("createdAt"), millis=True),
            tags=[t for t in (cats.get("team"), cats.get("commitment")) if t],
        ))
    return jobs


def workable(account: str) -> list[Job]:
    data = get_json(f"https://apply.workable.com/api/v1/widget/accounts/{account}", {"details": "true"})
    company = data.get("name") or account
    jobs = []
    for item in data.get("jobs", []):
        place = ", ".join(p for p in (item.get("city"), item.get("country")) if p)
        if item.get("telecommuting"):
            place = f"Remote {place}".strip()
        jobs.append(Job(
            source="workable",
            source_id=f"{account}-{item.get('shortcode')}",
            title=item.get("title", ""),
            company=company,
            url=item.get("url") or item.get("application_url") or "",
            description=clean_html(item.get("description")),
            location=place,
            posted_at=parse_iso(item.get("published_on") or item.get("created_at")),
        ))
    return jobs
