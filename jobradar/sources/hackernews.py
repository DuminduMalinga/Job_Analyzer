"""Hacker News monthly "Ask HN: Who is hiring?" thread, via the free Algolia API.

Each top-level comment is one company's post. Only posts that mention
remote work are kept, since most others are on-site in the US or Europe.
"""
from __future__ import annotations

import re

from ..models import Job, clean_html
from . import get_json, parse_iso

SEARCH = "https://hn.algolia.com/api/v1/search_by_date"
ITEM = "https://hn.algolia.com/api/v1/items/{id}"
REMOTE_RE = re.compile(r"\bremote\b", re.I)
SEEKER_RE = re.compile(r"\s*(location|remote|willing to relocate)\s*:", re.I)


def _latest_thread_id() -> str | None:
    data = get_json(SEARCH, {"tags": "story,author_whoishiring", "query": "who is hiring", "hitsPerPage": 5})
    for hit in data.get("hits", []):
        if "who is hiring" in (hit.get("title") or "").lower():
            return hit["objectID"]
    return None


def fetch() -> list[Job]:
    thread_id = _latest_thread_id()
    if not thread_id:
        return []
    thread = get_json(ITEM.format(id=thread_id))
    jobs = []
    for c in thread.get("children", []):
        text = clean_html(c.get("text"))
        if not text or not REMOTE_RE.search(text):
            continue
        first_line = text.splitlines()[0]
        if SEEKER_RE.match(first_line):
            continue  # a job seeker's post placed in the wrong thread
        parts = [p.strip() for p in first_line.split("|")]
        company = parts[0][:80] if parts else "HN post"
        title = " | ".join(parts[1:3])[:150] if len(parts) > 1 else first_line[:150]
        jobs.append(Job(
            source="hn",
            source_id=str(c["id"]),
            title=title or first_line[:150],
            company=company,
            url=f"https://news.ycombinator.com/item?id={c['id']}",
            description=text,
            location="Remote (see post)",
            posted_at=parse_iso(c.get("created_at")),
        ))
    return jobs
