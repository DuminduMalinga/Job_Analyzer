"""One run: fetch jobs, skip ones already seen, score the new ones, alert on good fits.

    python -m jobradar.main            # normal run
    python -m jobradar.main --dry-run  # fetch and filter only: no scoring, no Telegram, no database writes
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tomllib
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

from .db import Store
from .filters import passes_prefilter, too_old
from .models import Job
from .sources import arbeitnow, ats, hackernews, remotive, rooster, topjobs, xpressjobs

ROOT = Path(__file__).resolve().parent.parent


def load_profile() -> dict:
    # PROFILE_JSON lets you keep the profile in a GitHub secret instead of the repo.
    raw = os.getenv("PROFILE_JSON", "").strip()
    return json.loads(raw) if raw else json.loads((ROOT / "profile.json").read_text(encoding="utf-8"))


def remotive_due(force: bool) -> bool:
    """Remotive asks for only a few calls a day: run it in the first half hour of every 6th hour."""
    now = datetime.now(timezone.utc)
    return force or (now.hour % 6 == 0 and now.minute < 30)


def collect(cfg: dict, all_sources: bool) -> list[Job]:
    src = cfg["sources"]
    tasks = []
    if src.get("rooster"):
        tasks.append(("rooster", rooster.fetch))
    if src.get("xpressjobs"):
        tasks.append(("xpressjobs", xpressjobs.fetch))
    if src.get("topjobs"):
        tasks.append(("topjobs", topjobs.fetch))
    if src.get("remotive") and remotive_due(all_sources):
        tasks.append(("remotive", remotive.fetch))
    if src.get("arbeitnow"):
        tasks.append(("arbeitnow", arbeitnow.fetch))
    if src.get("hackernews"):
        tasks.append(("hackernews", hackernews.fetch))
    for kind in ("greenhouse", "lever"):
        for name in src.get(kind, []):
            tasks.append((f"{kind}/{name}", lambda k=kind, n=name: getattr(ats, k)(n)))

    jobs: list[Job] = []
    for label, fn in tasks:
        try:
            found = fn()
            print(f"{label}: {len(found)} jobs")
            jobs.extend(found)
        except Exception as e:  # one broken source shouldn't stop the run
            print(f"{label}: FAILED ({e})")
    return jobs


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="no AI, no Telegram, no database writes")
    parser.add_argument("--all-sources", action="store_true", help="include Remotive even if it isn't due")
    args = parser.parse_args()
    # Windows consoles default to a code page that can't print many job titles.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    load_dotenv(ROOT / ".env")
    cfg = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))
    alerts = cfg["alerts"]

    dry = args.dry_run
    jobs = collect(cfg, all_sources=args.all_sources or dry)
    store = Store()
    if not store.persistent:
        print("DATABASE_URL is not set: seen jobs are only remembered for this run.")
    new = store.filter_new(jobs)
    print(f"\n{len(jobs)} jobs fetched, {len(new)} new")

    candidates = []
    for job in new:
        if too_old(job, alerts["max_age_days"]) or not passes_prefilter(job, cfg["prefilter"]):
            if not dry:
                store.save(job)  # remember it so it's skipped next time
        else:
            candidates.append(job)
    candidates.sort(key=lambda j: j.posted_at or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
    print(f"{len(candidates)} passed the keyword filter")

    if dry:
        for j in candidates[:30]:
            print(f"  - [{j.source}] {j.title} @ {j.company} ({j.location})")
        if len(candidates) > 30:
            print(f"  ... and {len(candidates) - 30} more")
        store.close()
        return

    from .notify import send_alert, telegram_configured
    from .scoring import make_scorer

    scorer = make_scorer(load_profile(), cfg["ai"])
    batch = candidates[: alerts["max_ai_per_run"]]
    if len(candidates) > len(batch):
        print(f"Scoring {len(batch)} now; {len(candidates) - len(batch)} wait for the next run.")
    sent = failed = 0
    for job in batch:
        if job.load_details:
            try:
                job.load_details(job)
            except Exception as e:  # score with what we have
                print(f"  couldn't load full advert for {job.title}: {e}")
        s = scorer.score(job)
        threshold = alerts["min_score"] if s.by_ai else alerts.get("keyword_min_score", 80)
        good = s.score >= threshold
        print(f"  {s.score:3d}{'' if s.by_ai else 'k'}  {job.title} @ {job.company}")
        notified = send_alert(job, s) if good else False
        sent += notified
        if good and not notified and telegram_configured():
            failed += 1  # not saved, so the next run scores it and tries the alert again
            continue
        store.save(job, s.score, s.verdict, s.matched, s.missing, notified)
    print(f"\nDone. {sent} alert(s) sent.")
    store.close()
    if failed:
        # Mark the run as failed so GitHub shows it in red.
        sys.exit(f"{failed} alert(s) could not be sent. They will be retried on the next run.")


if __name__ == "__main__":
    main()
