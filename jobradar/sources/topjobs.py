"""topjobs.lk: Sri Lanka's largest job site.

Reads the IT software and IT hardware/networks category pages. The list only
has the title, company and town; most adverts are a picture, which is loaded
(only for jobs that pass the keyword filter) so the AI can read it.
"""
from __future__ import annotations

import html
import re
from datetime import datetime, timezone
from urllib.parse import urljoin

import requests

from ..models import Job, clean_html
from . import HEADERS, TIMEOUT

BASE = "https://www.topjobs.lk/"
LIST = BASE + "applicant/vacancybyfunctionalarea.jsp"
ADVERT = BASE + "employer/JobAdvertismentServlet"
# SDQ = IT-Sware/DB/QA/Web/Graphics/GIS, HNS = IT-HWare/Networks/Systems
CATEGORIES = ("SDQ", "HNS")

_ROW_RE = re.compile(r'<tr id="tr\d+" onclick="createAlert\(\'\d+\',\'([^\']*)\',\'(\d+)\',\'([^\']*)\'.*?</tr>', re.S)
_TITLE_RE = re.compile(r"<h2>\s*<span>(.*?)</span>", re.S)
_COMPANY_RE = re.compile(r"<h1>(.*?)</h1>", re.S)
_CELLS_RE = re.compile(r'<td width="12%"[^>]*>\s*([^<]*?)\s*</td>', re.S)
_TOWN_RE = re.compile(r'<td width="8%"[^>]*>\s*([^<]*?)\s*</td>', re.S)
_DESC_RE = re.compile(r'<td width="35%">(.*?)</td>', re.S)
_REMARK_RE = re.compile(r'<div id="remark"[^>]*>(.*?)</div>', re.S)
_IMG_RE = re.compile(r'<img[^>]+src="([^"]+)"', re.I)


def _date(text: str) -> datetime | None:
    try:
        return datetime.strptime(text.strip(), "%a %b %d %Y").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _text(fragment: str) -> str:
    text = html.unescape(re.sub(r"<[^>]+>", " ", fragment)).strip()
    # topjobs sends dashes as "?" (lost in its own encoding); put a dash back.
    return re.sub(r"\s\?\s", " - ", text)


def _advert_url(ac: str, jc: str, ec: str) -> str:
    return f"{ADVERT}?ac={ac}&jc={jc}&ec={ec}"


def _load_details(job: Job) -> None:
    page = requests.get(job.url, headers=HEADERS, timeout=TIMEOUT).text
    m = _REMARK_RE.search(page)
    if not m:
        return
    remark = m.group(1)
    text = clean_html(remark)
    if text:
        job.description = f"{job.description}\n\n{text}".strip()
    img = _IMG_RE.search(remark)
    if img:
        job.image_url = urljoin(BASE, img.group(1))


def fetch() -> list[Job]:
    jobs = []
    for fa in CATEGORIES:
        page = requests.get(LIST, params={"FA": fa}, headers=HEADERS, timeout=TIMEOUT).text
        for row in _ROW_RE.finditer(page):
            ac, jc, ec = row.groups()
            block = row.group(0)
            title = _TITLE_RE.search(block)
            company = _COMPANY_RE.search(block)
            dates = _CELLS_RE.findall(block)
            town = _TOWN_RE.search(block)
            desc = _DESC_RE.search(block)
            description = _text(desc.group(1)) if desc else ""
            if description.lower().startswith("please refer the vacancy"):
                description = ""
            jobs.append(Job(
                source="topjobs",
                source_id=jc,
                title=_text(title.group(1)) if title else "",
                company=_text(company.group(1)) if company else "",
                url=_advert_url(ac, jc, ec),
                description=description,
                location=f"{_text(town.group(1))}, Sri Lanka" if town and _text(town.group(1)) else "Sri Lanka",
                posted_at=_date(dates[0]) if dates else None,
                load_details=_load_details,
            ))
    return jobs
