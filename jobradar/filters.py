"""Cheap keyword checks that run before the AI, to keep costs down."""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from functools import lru_cache

from .models import Job


@lru_cache(maxsize=None)
def _word_re(keyword: str) -> re.Pattern:
    # Whole-word match, so "ios" doesn't match "scenarios".
    return re.compile(r"(?<![a-z0-9])" + re.escape(keyword.strip().lower()) + r"(?![a-z0-9])")


def _has_any(text: str, keywords: list[str]) -> bool:
    return any(_word_re(k).search(text) for k in keywords if k.strip())


def too_old(job: Job, max_age_days: int) -> bool:
    if job.posted_at is None:
        return False
    posted = job.posted_at if job.posted_at.tzinfo else job.posted_at.replace(tzinfo=timezone.utc)
    return posted < datetime.now(timezone.utc) - timedelta(days=max_age_days)


def passes_prefilter(job: Job, cfg: dict) -> bool:
    if _has_any(job.title.lower(), cfg.get("exclude_title_keywords", [])):
        return False
    text = f"{job.title} {' '.join(job.tags)} {job.description}".lower()
    return _has_any(text, cfg.get("include_keywords", []))
