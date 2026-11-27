"""Scores how well a job fits the profile.

Three scorers share one interface (score(job) -> Score | None):
- GeminiScorer: Google Gemini, free tier (default)
- ClaudeScorer: Anthropic Claude (needs paid API credits)
- KeywordScorer: no AI, free, used when the AI is missing or fails
"""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass

from .models import Job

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
List at most 6 matched skills and at most 4 missing skills. Write the verdict in plain English, in one sentence.
Reply with JSON only."""


@dataclass
class Score:
    score: int
    verdict: str
    matched: list[str]
    missing: list[str]
    by_ai: bool = True


def _post_text(job: Job) -> str:
    return (
        f"Score this job post:\n\n"
        f"Title: {job.title}\nCompany: {job.company}\nLocation: {job.location}\n"
        f"Source: {job.source}\nTags: {', '.join(job.tags)}\n\n"
        f"Description:\n{job.description[:_MAX_DESCRIPTION_CHARS]}"
    )


def _from_json(text: str) -> Score | None:
    try:
        data = json.loads(text)
        return Score(
            score=max(0, min(100, int(data["score"]))),
            verdict=str(data["verdict"]),
            matched=[str(s) for s in data.get("matched_skills", [])][:6],
            missing=[str(s) for s in data.get("missing_skills", [])][:4],
        )
    except (json.JSONDecodeError, KeyError, TypeError, ValueError):
        return None


_MAX_IMAGE_BYTES = 8 * 1024 * 1024
_IMAGE_TYPES = {"image/png", "image/jpeg", "image/webp", "image/gif"}


def _download_image(url: str) -> tuple[bytes, str] | None:
    """Download a job advert picture for the AI. Returns None if it can't."""
    import requests

    from .sources import HEADERS

    for _ in range(2):  # some sites drop large downloads now and then
        try:
            resp = requests.get(url, headers=HEADERS, timeout=60)
            resp.raise_for_status()
            mime = resp.headers.get("content-type", "").split(";")[0].strip().lower()
            if mime == "image/jpg":
                mime = "image/jpeg"
            if mime not in _IMAGE_TYPES or len(resp.content) > _MAX_IMAGE_BYTES:
                return None
            return resp.content, mime
        except requests.RequestException:
            continue
    print(f"  couldn't download advert image: {url}")
    return None


# --------------------------------------------------------------------------- Gemini
class GeminiScorer:
    name = "gemini"

    def __init__(self, profile: dict, model: str, delay_seconds: float = 4.0) -> None:
        from google import genai
        from google.genai import types

        self.types = types
        self.model = model
        self.delay = delay_seconds  # stay under the free tier's requests-per-minute limit
        self.client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
        self.config = types.GenerateContentConfig(
            system_instruction=SYSTEM.format(profile=json.dumps(profile, indent=2)),
            response_mime_type="application/json",
            response_json_schema=SCHEMA,
            thinking_config=types.ThinkingConfig(thinking_level="LOW"),
        )
        self._last_call = 0.0

    def score(self, job: Job) -> Score | None:
        from google.genai import errors

        wait = self.delay - (time.monotonic() - self._last_call)
        if wait > 0:
            time.sleep(wait)
        self._last_call = time.monotonic()
        contents: list = [_post_text(job)]
        image = _download_image(job.image_url) if job.image_url else None
        if image:
            data, mime = image
            contents = [self.types.Part.from_bytes(data=data, mime_type=mime),
                        _post_text(job) + "\n\nThe job advert image is attached; read it for the details."]
        try:
            resp = self.client.models.generate_content(
                model=self.model, contents=contents, config=self.config
            )
        except errors.APIError as e:
            if image and e.code == 400:
                # Gemini couldn't read the picture: try again with the text only.
                print("  Gemini couldn't read the advert image; scoring from text only")
                job.image_url = ""
                return self.score(job)
            print(f"  Gemini error {e.code}: {str(e)[:150]}")
            return None
        except Exception as e:  # network drops etc.; the SDK already retried
            print(f"  Gemini connection problem: {type(e).__name__}: {str(e)[:120]}")
            return None
        return _from_json(resp.text or "")


# --------------------------------------------------------------------------- Claude
class ClaudeScorer:
    name = "claude"
    _FALLBACK_MODELS = {"claude-opus-5-5", "claude-sonnet-5-5", "claude-fable-5-2"}

    def __init__(self, profile: dict, model: str) -> None:
        import anthropic

        self.anthropic = anthropic
        self.model = model
        self.system = SYSTEM.format(profile=json.dumps(profile, indent=2))
        self.client = anthropic.Anthropic()

    def score(self, job: Job) -> Score | None:
        anthropic = self.anthropic
        kwargs = dict(
            model=self.model,
            max_tokens=2000,
            system=self.system,
            messages=[{"role": "user", "content": _post_text(job)}],
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
        )
        if self.model in self._FALLBACK_MODELS:
            kwargs.update(betas=["server-side-fallback-2026-07-01"], fallbacks="default")
        try:
            resp = self.client.beta.messages.create(**kwargs)
        except anthropic.RateLimitError:
            print("  Claude rate limited")
            return None
        except anthropic.APIStatusError as e:
            print(f"  Claude error {e.status_code}")
            return None
        except anthropic.APIConnectionError:
            print("  Claude connection error")
            return None
        except Exception as e:  # anything unexpected: fall back for this job
            print(f"  Claude problem: {type(e).__name__}")
            return None
        if resp.stop_reason == "refusal":
            return Score(0, "Model declined to score this post.", [], [])
        return _from_json(next((b.text for b in resp.content if b.type == "text"), ""))


# --------------------------------------------------------------------------- Keywords
_JUNIOR_RE = re.compile(r"\b(intern|internship|trainee|graduate|junior|jr\.?|entry[- ]level|associate)\b", re.I)
_SENIOR_RE = re.compile(r"\b(senior|sr\.?|lead|principal|staff|manager|head of|director|architect)\b", re.I)
_YEARS_RE = re.compile(r"(\d+)\s*\+?\s*(?:-\s*\d+\s*)?(?:years|yrs)", re.I)
_LOCAL_RE = re.compile(r"\b(sri lanka|colombo|kandy|matale|lk)\b", re.I)
_WORLDWIDE_RE = re.compile(r"\b(worldwide|anywhere|global|asia|apac|south asia)\b", re.I)
_RESTRICTED_RE = re.compile(r"\b(us only|usa only|u\.s\. only|eu only|uk only|us-based|must be (?:located|based) in)\b", re.I)


class KeywordScorer:
    """No AI: scores by skill overlap, seniority words and location words."""

    name = "keywords"

    def __init__(self, profile: dict) -> None:
        skills = profile.get("skills", {})
        self.weights = {}
        for level, pts in (("strong", 3), ("good", 2), ("familiar", 1)):
            for s in skills.get(level, []):
                self.weights[s] = pts
        self.max_points = 18  # matching ~6 strong skills counts as a full skill score

    def score(self, job: Job) -> Score:
        text = f"{job.title}\n{' '.join(job.tags)}\n{job.description}"
        low = text.lower()
        matched = [s for s in self.weights if re.search(r"(?<![a-z0-9])" + re.escape(s.lower()) + r"(?![a-z0-9])", low)]
        skill_pts = min(self.max_points, sum(self.weights[s] for s in matched))

        years = [int(m) for m in _YEARS_RE.findall(text) if int(m) < 30]
        seniority_ok = not _SENIOR_RE.search(job.title) and not (years and min(years) >= 2)
        junior_bonus = 10 if _JUNIOR_RE.search(job.title) else 0

        place = f"{job.location}\n{job.description}"
        location_ok = bool(_LOCAL_RE.search(place)) or (
            "remote" in place.lower() and not _RESTRICTED_RE.search(place)
            and (_WORLDWIDE_RE.search(place) is not None or "remote" in job.location.lower())
        )

        score = round(skill_pts / self.max_points * 60) + (20 if seniority_ok else 0) + junior_bonus + (10 if location_ok else 0)
        if not (seniority_ok and location_ok):
            score = min(score, 50)
        notes = []
        if not seniority_ok:
            notes.append("looks too senior")
        if not location_ok:
            notes.append("location may not suit you")
        verdict = f"Keyword match on {len(matched)} of your skills" + (f"; {', '.join(notes)}." if notes else ".")
        return Score(min(score, 100), verdict + " (keyword score, AI not used)", matched[:6], [], by_ai=False)


# --------------------------------------------------------------------------- choose
class ScorerWithFallback:
    """Uses the AI scorer; if it fails for a job, falls back to keyword scoring.

    After 3 AI failures in a row (e.g. the free daily limit is used up), it
    stops calling the AI for the rest of the run.
    """

    def __init__(self, primary, fallback: KeywordScorer) -> None:
        self.primary = primary
        self.fallback = fallback
        self.failures = 0
        self.name = primary.name if primary else fallback.name

    def score(self, job: Job) -> Score:
        if self.primary is not None and self.failures < 3:
            s = self.primary.score(job)
            if s is not None:
                self.failures = 0
                return s
            self.failures += 1
            if self.failures == 3:
                print("  AI failed 3 times in a row: using keyword scoring for the rest of this run.")
        return self.fallback.score(job)


def make_scorer(profile: dict, ai_cfg: dict) -> ScorerWithFallback:
    provider = (os.getenv("AI_PROVIDER") or ai_cfg.get("provider", "gemini")).strip().lower()
    primary = None
    if provider == "gemini" and os.getenv("GEMINI_API_KEY"):
        model = os.getenv("AI_MODEL") or ai_cfg.get("gemini_model", "gemini-3.5-flash-lite")
        primary = GeminiScorer(profile, model.strip(), float(ai_cfg.get("gemini_delay_seconds", 4)))
    elif provider == "claude" and os.getenv("ANTHROPIC_API_KEY"):
        model = os.getenv("AI_MODEL") or ai_cfg.get("claude_model", "claude-opus-5-5")
        primary = ClaudeScorer(profile, model.strip())
    elif provider not in ("keywords", "none"):
        print(f"No API key for AI provider '{provider}': using keyword scoring only.")
    scorer = ScorerWithFallback(primary, KeywordScorer(profile))
    print(f"Scoring with: {scorer.name}" + (f" ({primary.model})" if primary else ""))
    return scorer
