# GABRIS IMPEX S.R.L. - Python scraper

Scraper for the jobs of **GABRIS IMPEX S.R.L.** (CIF 3927339), published on:
- 9to5.ro: https://www.9to5.ro/company/gabris-impex-srl/
- Official career page (undated): https://www.gabris.ro/cariere/

## How it works
1. Reads the public 9to5.ro REST API (`?search=GABRIS`) and each job's JSON-LD `JobPosting`.
2. Keeps only active jobs of **GABRIS IMPEX SRL**, published in the last 180 days.
3. Explicitly rejects `GABRIS BETON S.R.L.` — a different legal entity (9to5 company ID 4105).
4. Ignores the portal's application address (`jobs@9to5.ro`) and the ANAF phone.
5. Checks the URLs already uploaded on peviitor for this CIF (anti-duplication).
6. ANOFM has 0 jobs for this CIF, so there is no overlap with the general ANOFM runner.
7. With `--upload`, sends the new jobs to the peviitor API.

## Run
    python scraper.py            # dry run, prints the jobs
    python scraper.py --upload   # sends new jobs to peviitor

## Tests
    python -m unittest discover -s tests -v
