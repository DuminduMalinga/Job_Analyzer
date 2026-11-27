"""XpressJobs (xpress.jobs): Sri Lankan job board. Its robots.txt allows crawling.

Reads the IT software, IT hardware/networks, QA and tech-startup sectors from
the JSON API the website uses. The full advert (text or picture) is loaded
only for jobs that pass the keyword filter.
"""
from __future__ import annotations

from ..models import Job, clean_html
from . import get_json, parse_iso

SEARCH = "https://xpress.jobs/api/jobs/searchJobs"
DETAIL = "https://xpress.jobs/api/jobs/publishedJob"
# 30 = IT-SWare / Internet, 139 = IT-HWare / Networks, 134 = Quality Assurance, 142 = Startup / Tech-startup
SECTORS = "30,139,134,142"


def _load_details(job: Job) -> None:
    d = get_json(DETAIL, {"jobId": job.source_id})
    parts = [clean_html(d.get("jobInfo"))]
    for label, key in (("Experience", "experience"), ("Education", "education"), ("Salary", "salaryRange")):
        if d.get(key):
            parts.append(f"{label}: {d[key]}")
    text = "\n".join(p for p in parts if p)
    if text:
        job.description = f"{job.description}\n\n{text}".strip()
    if d.get("jobHasImage") and d.get("jobImageUri"):
        job.image_url = d["jobImageUri"]
    if d.get("createdDate"):
        job.posted_at = parse_iso(d["createdDate"])


def fetch(pages: int = 2, per_page: int = 50) -> list[Job]:
    jobs = []
    for page in range(1, pages + 1):
        items = get_json(SEARCH, {
            "page": page, "pageSize": per_page, "keyword": "", "locations": "", "sectors": SECTORS,
            "jobTypes": "", "careerLevels": "", "sortBy": "SortedCreateDate DESC",
            "byCVLess": "false", "byWalkIn": "false",
        })
        for item in items:
            location = (item.get("locations") or "").strip()
            if item.get("remote"):
                location = f"Remote / hybrid ({location})"
            jobs.append(Job(
                source="xpressjobs",
                source_id=str(item["jobId"]),
                title=(item.get("jobTitle") or "").strip(),
                company=(item.get("organizationName") or "").strip(),
                url=f"https://xpress.jobs/jobs/view/{item['jobId']}",
                description=item.get("overview") or "",
                location=location,
                tags=[t for t in [item.get("jobType")] if t],
                load_details=_load_details,
            ))
        if len(items) < per_page:
            break
    return jobs
