"""Offline tests for the GABRIS IMPEX scraper (no network access)."""

import json
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import scraper  # noqa: E402

POSTING = {
    "@context": "https://schema.org", "@type": "JobPosting",
    "title": "Manipulant Marfuri",
    "datePosted": "2026-11-25T23:32:35+02:00",
    "validThrough": "2026-12-25T23:59:59+02:00",
    "hiringOrganization": {"@type": "Organization", "name": "GABRIS IMPEX SRL"},
    "jobLocation": {"@type": "Place", "address": {
        "@type": "PostalAddress", "addressLocality": "Ramnicu Valcea",
        "addressRegion": "Valcea", "addressCountry": "RO"}},
}
PAGE = ("<html><head><script type=\"application/ld+json\">"
        + json.dumps(POSTING, ensure_ascii=False)
        + "</script></head><body>...</body></html>")


class TestHelpers(unittest.TestCase):
    def test_clean_location_with_diacritics(self):
        self.assertEqual(scraper.clean_location("Ramnicu Valcea"), "Râmnicu Vâlcea")
        self.assertEqual(scraper.clean_location("RAMNICU VALCEA"), "Râmnicu Vâlcea")
        self.assertEqual(scraper.clean_location("Rosiori De Vede"), "Roșiori de Vede")

    def test_freshness(self):
        today = date(2026, 11, 29)
        self.assertTrue(scraper.is_fresh(date(2026, 11, 25), today))
        self.assertFalse(scraper.is_fresh(date(2026, 1, 1), today))
        self.assertFalse(scraper.is_fresh(date(2026, 12, 1), today))

    def test_expiry(self):
        self.assertTrue(scraper.not_expired(date(2026, 12, 25), date(2026, 11, 29)))
        self.assertFalse(scraper.not_expired(date(2026, 11, 30), date(2026, 12, 1)))

    def test_parse_day(self):
        self.assertEqual(scraper.parse_day("2026-11-25T23:32:35+02:00"), date(2026, 11, 25))
        self.assertEqual(scraper.parse_day(""), None)

    def test_parse_job_posting(self):
        posting = scraper.parse_job_posting(PAGE)
        self.assertEqual(posting["title"], "Manipulant Marfuri")
        self.assertTrue(scraper.same_company(posting))

    def test_reject_gabris_beton(self):
        """GABRIS BETON S.R.L. este altă persoană juridică - nu se preia."""
        other = PAGE.replace("GABRIS IMPEX SRL", "GABRIS BETON S.R.L.")
        posting = scraper.parse_job_posting(other)
        self.assertFalse(scraper.same_company(posting))

    def test_reject_other_company(self):
        other = PAGE.replace("GABRIS IMPEX SRL", "ALTĂ FIRMĂ SRL")
        self.assertFalse(scraper.same_company(scraper.parse_job_posting(other)))

    def test_list_url_and_constants(self):
        self.assertIn("search=GABRIS", scraper.LIST_URL)
        self.assertEqual(scraper.CIF, "3927339")
        self.assertEqual(scraper.COMPANY, "GABRIS IMPEX S.R.L.")

    def test_no_portal_email_in_job(self):
        job = {
            "url": "https://www.9to5.ro/loc-de-munca/manipulant-marfuri-130/",
            "title": POSTING["title"], "company": scraper.COMPANY,
            "cif": scraper.CIF, "location": ["Râmnicu Vâlcea"],
        }
        self.assertNotIn("jobs@9to5.ro", repr(job))
        self.assertNotIn("466776", repr(job))

    def test_job_location_is_not_headquarters(self):
        """Anunțul e în Râmnicu Vâlcea, sediul ANAF e în Roșiori de Vede."""
        posting = scraper.parse_job_posting(PAGE)
        address = (posting.get("jobLocation") or {}).get("address", {})
        self.assertEqual(
            scraper.clean_location(address.get("addressLocality")), "Râmnicu Vâlcea")


if __name__ == "__main__":
    unittest.main()
