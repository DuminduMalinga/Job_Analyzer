"""Sends job alerts to Telegram. Without a bot token it just prints them."""
from __future__ import annotations

import html
import os

import requests

from .models import Job
from .scoring import Score


def _format(job: Job, s: Score) -> str:
    e = html.escape
    lines = [
        f"<b>{s.score}/100 · {e(job.title)}</b>",
        f"🏢 {e(job.company)}",
        f"📍 {e(job.location or 'Not stated')}",
        "",
        e(s.verdict),
    ]
    if s.matched:
        lines.append(f"✅ {e(', '.join(s.matched))}")
    if s.missing:
        lines.append(f"⚠️ Missing: {e(', '.join(s.missing))}")
    lines += ["", f'<a href="{e(job.url, quote=True)}">Open the job post</a> · via {e(job.source)}']
    return "\n".join(lines)


def telegram_configured() -> bool:
    return all(os.getenv(k, "").strip() for k in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"))


def send_alert(job: Job, s: Score) -> bool:
    text = _format(job, s)
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not telegram_configured():
        print("---- ALERT (Telegram not set up, printing instead) ----")
        print(text)
        return False
    try:
        resp = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True},
            timeout=30,
        )
    except requests.RequestException as e:
        # Print only the error type: the full message contains the URL with the bot token.
        print(f"  Telegram connection problem: {type(e).__name__}")
        return False
    if not resp.ok:
        print(f"  Telegram error {resp.status_code}: {resp.text[:200]}")
    return resp.ok
