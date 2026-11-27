from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable


@dataclass
class Job:
    source: str
    source_id: str
    title: str
    company: str
    url: str
    description: str = ""
    location: str = ""
    posted_at: datetime | None = None
    tags: list[str] = field(default_factory=list)
    # Many Sri Lankan job ads are a picture. The AI reads it when this is set.
    image_url: str = ""
    # Optional: fetches the full description/image. Only called for jobs that
    # pass the keyword filter, to avoid loading hundreds of pages each run.
    load_details: Callable[["Job"], None] | None = field(default=None, repr=False, compare=False)

    @property
    def id(self) -> str:
        return f"{self.source}:{self.source_id}"

    @property
    def dedupe_key(self) -> str:
        """Same job posted on two sources gets the same key."""
        norm = lambda s: re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()
        return f"{norm(self.company)}|{norm(self.title)}"


_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


def clean_html(text: str | None) -> str:
    """Turn an HTML job description into plain text."""
    if not text:
        return ""
    text = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</h\d>", "\n", text)
    text = _TAG_RE.sub(" ", text)
    text = html.unescape(text)
    lines = [_WS_RE.sub(" ", line).strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line)
