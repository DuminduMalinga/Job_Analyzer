"""Asks Claude how well a job fits the profile, and gets back a score as JSON."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass

import anthropic

from .models import Job

# Models that support the server-side refusal fallback.
_FALLBACK_MODELS = {"claude-opus-5-5", "claude-sonnet-5-5", "claude-fable-5-2"}
# Job posts are usually 1-3k words; this only guards against huge pages.
_MAX_DESCRIPTION_CHARS = 15000

SCHEMA = {
    "type": "object",
    "properties": {
        "score": {"type": "integer", "description": "0-100 fit score"},
        "verdict": {"type": "string", "description": "One sentence on why it does or doesn't fit"},
        "matched_skills": {"type": "array", "items": {"type": "string"}},
        "missing_skills": {"type": "array", "items": {"type": "string"}},
        "seniority_ok": {"type": "boolean"},
        "location_ok": {"type": "boolean"},
    },
    "required": ["score", "verdict", "matched_skills", "missing_skills", "seniority_ok", "location_ok"],
    "additionalProperties": False,
}

SYSTEM = """You screen job posts for one candidate and score how well each one fits them.

Candidate profile:
{profile}

Scoring guide:
- 85-100: strong fit. Right seniority (intern, trainee, junior or entry level), the location works, and most required skills match. Flutter or mobile roles that fit belong here.
- 70-84: good fit worth applying to. Right seniority and location, with a few skill gaps the candidate could close quickly.
- 40-69: partial fit. Related work, but notable gaps or an unclear location or seniority.
- 0-39: poor fit. Wrong seniority (asks for 2+ years or a senior title), a location the candidate can't work from (on-site outside Sri Lanka, or remote limited to countries that exclude Sri Lanka), or an unrelated field.
If seniority_ok or location_ok is false, keep the score at 50 or below.
List at most 6 matched skills and at most 4 missing skills. Write the verdict in plain English, in one sentence."""


@dataclass
class Score:
    score: int
    verdict: str
    matched: list[str]
    missing: list[str]


class Scorer:
    def __init__(self, profile: dict, model: str) -> None:
        self.model = os.getenv("AI_MODEL", "").strip() or model
        self.system = SYSTEM.format(profile=json.dumps(profile, indent=2))
        self.client = anthropic.Anthropic()

    def score(self, job: Job) -> Score | None:
        """Return the score, or None if the job couldn't be scored this time."""
        post = (
            f"Title: {job.title}\nCompany: {job.company}\nLocation: {job.location}\n"
            f"Source: {job.source}\nTags: {', '.join(job.tags)}\n\n"
            f"Description:\n{job.description[:_MAX_DESCRIPTION_CHARS]}"
        )
        kwargs = dict(
            model=self.model,
            max_tokens=2000,
            system=self.system,
            messages=[{"role": "user", "content": f"Score this job post:\n\n{post}"}],
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
        )
        if self.model in _FALLBACK_MODELS:
            kwargs.update(betas=["server-side-fallback-2026-07-01"], fallbacks="default")
        try:
            resp = self.client.beta.messages.create(**kwargs)
        except anthropic.RateLimitError:
            print(f"  rate limited, will retry next run: {job.title}")
            return None
        except anthropic.APIStatusError as e:
            print(f"  AI error {e.status_code}, will retry next run: {job.title}")
            return None
        except anthropic.APIConnectionError:
            print(f"  AI connection error, will retry next run: {job.title}")
            return None

        if resp.stop_reason == "refusal":
            return Score(0, "Model declined to score this post.", [], [])
        text = next((b.text for b in resp.content if b.type == "text"), "")
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            print(f"  unreadable AI reply, will retry next run: {job.title}")
            return None
        return Score(
            score=max(0, min(100, int(data["score"]))),
            verdict=data["verdict"],
            matched=data["matched_skills"],
            missing=data["missing_skills"],
        )
