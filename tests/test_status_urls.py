"""The same-role pre-check's confirmation line in the status op: the
posting url and the applied date(s) ride the same read the pre-check
already fires, so the agent can push the prior thread (company, role,
url, applied date(s)) to the user for URL-level confirmation instead of
calling the apply/re-apply from the title. A title match is not a
posting match — the store is what tells the two apart."""
import pathlib
import tempfile
import unittest

import scripts.store as store

COMPANY = "Acme"
ROLE = "Forward Deployed Engineer"
URL_A = "https://jobs.example.com/a"
URL_B = "https://jobs.example.com/b"


class TestStatusUrls(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = pathlib.Path(self.tmp.name) / "t.db"
        store.db_connect(self.db)

    def tearDown(self):
        self.tmp.cleanup()

    def row(self):
        rows = store.status(self.db, company=COMPANY)
        self.assertEqual(len(rows), 1)
        return rows[0]

    def test_single_application_url_and_dates(self):
        store.log_event(self.db, "3/2/2026", "Job Application", COMPANY,
                        ROLE, "Company Portal", "Application Submitted",
                        "submitted", url=URL_A)
        (comp, role, st, sd, req, url, applied, _le, _ad, _at, _ao) = \
            self.row()
        self.assertEqual((st, sd), ("submitted", "3/2/2026"))
        self.assertEqual(url, URL_A)
        self.assertEqual(applied, "3/2/2026")

    def test_attached_posting_link_surfaces_when_no_event_url(self):
        # The legacy shape: a submission logged before the --url field
        # (no event url) with the posting attached later by the typed
        # upsert. The confirmation line still shows the link.
        store.log_event(self.db, "3/2/2026", "Job Application", COMPANY,
                        ROLE, "Company Portal", "Application Submitted",
                        "submitted, no link on file")
        jo_id = store.upsert_job_opening(
            self.db, COMPANY, ROLE, url=URL_A)
        store.upsert_application(self.db, COMPANY, ROLE,
                                 job_opening_id=jo_id)
        row = self.row()
        self.assertEqual(row[5], URL_A)
        self.assertEqual(row[6], "3/2/2026")

    def test_no_url_prints_empty_and_dates_still_shown(self):
        store.log_event(self.db, "3/2/2026", "Job Application", COMPANY,
                        ROLE, "Company Portal", "Application Submitted",
                        "submitted, no link on file")
        row = self.row()
        self.assertEqual(row[5], None)   # url
        self.assertEqual(row[6], "3/2/2026")  # applied_dates

    def test_reapply_dates_accumulate_in_order(self):
        # Two submissions on the same thread (rejected in between): the
        # confirmation line shows both dates, oldest first.
        store.log_event(self.db, "3/2/2026", "Job Application", COMPANY,
                        ROLE, "Company Portal", "Application Submitted",
                        "first submission", url=URL_A)
        store.log_event(self.db, "3/9/2026", "Job Application", COMPANY,
                        ROLE, "Email", "Not Selected", "no longer moving")
        store.log_event(self.db, "3/20/2026", "Job Application", COMPANY,
                        ROLE, "Company Portal", "Application Submitted",
                        "re-apply", url=URL_B)
        row = self.row()
        self.assertEqual(row[6], "3/2/2026,3/20/2026")
        # The confirmation line carries the link the user most recently
        # confirmed on this thread (the newest event url); the older
        # link stays on its event row.
        self.assertEqual(row[5], URL_B)
        self.assertEqual(row[2], "submitted")  # the re-apply flipped it

    def test_neutral_events_do_not_count_as_applied(self):
        store.log_event(self.db, "3/2/2026", "Job Application", COMPANY,
                        ROLE, "Company Portal", "Application Submitted",
                        "submitted", url=URL_A)
        store.log_event(self.db, "3/4/2026", "Outreach", COMPANY, ROLE,
                        "Email", "Outreach", "touch")
        store.log_event(self.db, "3/5/2026", "Profile Updated", COMPANY,
                        ROLE, "Email", "Profile Updated", "updated")
        row = self.row()
        self.assertEqual(row[6], "3/2/2026")


if __name__ == "__main__":
    unittest.main()
