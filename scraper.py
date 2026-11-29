#!/usr/bin/env python3
"""Scraper pentru GABRIS IMPEX S.R.L. (CIF 3927339) - peviitor.ro.

Sursa publică, fără autentificare: REST API-ul 9to5.ro
``/wp-json/wp/v2/job-listings?search=GABRIS``, cu JSON-LD ``JobPosting``
de pe fiecare pagină.

La 29.11.2026 firma are 1 anunț ``status-publish`` (publicat 25.11.2026,
valabil până la 25.12.2026): „Manipulant Marfuri”, 2 posturi, în
Râmnicu Vâlcea. ATENȚIE: aceeași căutare returnează și anunțul firmei
distincte ``GABRIS BETON S.R.L.`` (CUI diferit) - este respins explicit.
ANOFM are 0 oferte pentru acest CIF, deci nu există risc de dublare cu
runnerul general ANOFM. ``/v1/scraper/jobs/?cif=3927339`` dă 404 (0 joburi),
iar GitHub nu are niciun runner dedicat acestei firme. Scraperul general
9to5.ro lipsește (issue peviitor-ro/anofm_scraper#8).

Reguli respectate:
  - numai GET public, fără autentificare;
  - doar anunțuri proaspete (<= 180 zile) și neexpirate;
  - ignorăm ``_application`` (jobs@9to5.ro - adresa portalului, nu a firmei);
  - nu confundăm GABRIS IMPEX cu GABRIS BETON S.R.L. (alt CUI);
  - anti-dublare: verificăm URL-urile deja prezente pe CIF în peviitor;
  - ``python scraper.py`` = dry run; ``python scraper.py --upload`` = upload.
"""

import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone

import nine_to_five

CIF = "3927339"
COMPANY = "GABRIS IMPEX S.R.L."
LIST_URL = ("https://www.9to5.ro/wp-json/wp/v2/job-listings?search="
            + urllib.parse.quote("GABRIS") + "&per_page=100")
PEVIITOR_JOBS_URL = "https://api.peviitor.ro/v1/scraper/jobs/?cif=" + CIF
UPLOAD_URL = "https://api.peviitor.ro/v1/scraper/jobs/upload/"
USER_AGENT = "gabris-impex-srl-python-scraper"
FRESH_DAYS = 180

CITY_FIXES = {
    "RAMNICU VALCEA": "Râmnicu Vâlcea",
    "ROSIORI DE VEDE": "Roșiori de Vede",
    "BUCURESTI": "București",
}


def fetch(url):
    """GET public cu User-Agent explicit."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read().decode("utf-8", "replace")


def clean_location(raw):
    value = (raw or "").strip()
    key = value.upper()
    return CITY_FIXES.get(key, value.title() if value.isupper() else value)


def parse_day(value):
    """Extrage data (YYYY-MM-DD) din datePosted / validThrough."""
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def is_fresh(day, today=None):
    today = today or date.today()
    return bool(day and timedelta(days=0) <= today - day <= timedelta(days=FRESH_DAYS))


def not_expired(day, today=None):
    return bool(day is None or day >= (today or date.today()))


def parse_job_posting(html):
    """Extrage JSON-LD JobPosting (primul obiect de tip JobPosting)."""
    for match in re.finditer(
            r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>',
            html, re.I | re.S):
        try:
            data = json.loads(match.group(1))
        except ValueError:
            continue
        candidates = data if isinstance(data, list) else [data]
        for obj in candidates:
            if isinstance(obj, dict) and obj.get("@type") == "JobPosting":
                return obj
    return None


def same_company(posting):
    """Doar GABRIS IMPEX SRL, NU GABRIS BETON S.R.L. (altă firmă)."""
    hiring = posting.get("hiringOrganization") or {}
    name = hiring.get("name", "") if isinstance(hiring, dict) else str(hiring)
    tokens = re.sub(r"\b(SC|SRL|S\.R\.L\.)\b", "", name.upper())
    return "GABRIS IMPEX" in tokens and "BETON" not in tokens


def jobs(today=None):
    """Anunțurile 9to5 publicate, ale firmei, proaspete și neexpirate."""
    rows = nine_to_five.fetch_rows("GABRIS", LIST_URL)
    if not isinstance(rows, list):
        return []
    result = []
    for row in rows:
        if row.get("status") != "publish" or not row.get("link"):
            continue
        posting = parse_job_posting(fetch(row["link"]))
        if not posting or not same_company(posting):
            continue
        day = parse_day(posting.get("datePosted"))
        expiry = parse_day(posting.get("validThrough"))
        if not is_fresh(day, today) or not not_expired(expiry, today):
            continue
        address = (posting.get("jobLocation") or {}).get("address", {})
        result.append({
            "url": row["link"],
            "title": posting.get("title", ""),
            "company": COMPANY,
            "cif": CIF,
            "location": [clean_location(address.get("addressLocality") or "Râmnicu Vâlcea")],
            "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "status": "scraped",
        })
    return result


def existing_urls():
    """URL-uri deja încărcate pe acest CIF (anti-dublare)."""
    try:
        raw = fetch(PEVIITOR_JOBS_URL)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return set()
        raise
    start = min([i for i in (raw.find("["), raw.find("{")) if i >= 0], default=-1)
    if start < 0:
        return set()
    try:
        parsed = json.loads(raw[start:])
    except ValueError:
        return set()
    docs = (parsed if isinstance(parsed, list)
            else (parsed.get("response") or {}).get("docs") or parsed.get("data") or [])
    return {str(doc.get("url")) for doc in docs
            if isinstance(doc, dict) and doc.get("url")}


def upload(items):
    """Trimite joburile către peviitor și întoarce răspunsul API-ului."""
    body = json.dumps(items, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        UPLOAD_URL, data=body, method="POST",
        headers={"Content-Type": "application/json", "User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read().decode("utf-8")


def main():
    found = jobs()
    print(f"9to5.ro: {len(found)} joburi")
    seen = set()
    unique = []
    for job in found:
        if job["url"] in seen:
            continue
        seen.add(job["url"])
        unique.append(job)

    existing = existing_urls() if "--upload" in sys.argv else set()
    to_send = [job for job in unique if job["url"] not in existing]

    print(f"Total joburi de trimis: {len(to_send)}")
    print(json.dumps(to_send, indent=2, ensure_ascii=False))

    if "--upload" in sys.argv:
        if to_send:
            print("Uploading...", upload(to_send))
        else:
            print("No new jobs - nothing to upload.")
    else:
        print("DRY RUN - nothing was sent. Run with --upload to send the jobs.")


if __name__ == "__main__":
    main()
