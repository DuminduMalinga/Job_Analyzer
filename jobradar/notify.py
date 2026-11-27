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


def send_alert(job: Job, s: Score) -> bool:
    text = _format(job, s)
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        print("---- ALERT (Telegram not set up, printing instead) ----")
        print(text)
        return False
    resp = requests.post(
        f"https://api.telegram.org/bot{token}/sendMessage",
        json={"chat_id": chat_id, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True},
        timeout=30,
    )
    if not resp.ok:
        print(f"  Telegram error {resp.status_code}: {resp.text[:200]}")
    return resp.ok
