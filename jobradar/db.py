"""Remembers which jobs were already seen, in Neon Postgres.

Without DATABASE_URL it falls back to memory only, which is enough for a
local test run (but every run will then treat all jobs as new).
"""
from __future__ import annotations

import os
from pathlib import Path

from .models import Job

SCHEMA = (Path(__file__).resolve().parent.parent / "schema.sql").read_text(encoding="utf-8")


class Store:
    def __init__(self) -> None:
        url = os.getenv("DATABASE_URL", "").strip()
        self.conn = None
        self._mem_ids: set[str] = set()
        self._mem_keys: set[str] = set()
        if url:
            import psycopg

            self.conn = psycopg.connect(url, autocommit=True)
            with self.conn.cursor() as cur:
                cur.execute(SCHEMA)

    @property
    def persistent(self) -> bool:
        return self.conn is not None

    def filter_new(self, jobs: list[Job]) -> list[Job]:
        """Return only jobs not seen before (by id or by company+title)."""
        if not jobs:
            return []
        if self.conn is None:
            ids, keys = self._mem_ids, self._mem_keys
        else:
            with self.conn.cursor() as cur:
                cur.execute(
                    "SELECT id, dedupe_key FROM seen_jobs WHERE id = ANY(%s) OR dedupe_key = ANY(%s)",
                    ([j.id for j in jobs], [j.dedupe_key for j in jobs]),
                )
                rows = cur.fetchall()
            ids = {r[0] for r in rows}
            keys = {r[1] for r in rows}
        new, batch_keys = [], set()
        for j in jobs:
            if j.id in ids or j.dedupe_key in keys or j.dedupe_key in batch_keys:
                continue
            batch_keys.add(j.dedupe_key)
            new.append(j)
        return new

    def save(self, job: Job, score: int | None = None, verdict: str | None = None,
             matched: list[str] | None = None, missing: list[str] | None = None,
             notified: bool = False) -> None:
        if self.conn is None:
            self._mem_ids.add(job.id)
            self._mem_keys.add(job.dedupe_key)
            return
        with self.conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO seen_jobs
                    (id, source, title, company, url, location, posted_at, dedupe_key,
                     score, verdict, matched, missing, notified)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT (id) DO NOTHING
                """,
                (job.id, job.source, job.title, job.company, job.url, job.location,
                 job.posted_at, job.dedupe_key, score, verdict, matched, missing, notified),
            )

    def close(self) -> None:
        if self.conn is not None:
            self.conn.close()
