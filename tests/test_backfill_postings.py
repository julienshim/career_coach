"""The one-shot backfill-postings op: the pre-URL-field submissions carry
their posting link only in the free-text note, so the backfill parses the
notes, upserts the postings (key: company + role + the last link in the
note — a LinkedIn redirect in the same note is not the posting), and
attaches them to the unlinked applications. The op touches only the link
column and the posting table, never the events, so the ledger's export
stays byte-stable; the link column is repairable, so a second run creates
nothing."""
import pathlib
import tempfile
import unittest

import scripts.store as store


class TestBackfillPostings(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = pathlib.Path(self.tmp.name) / "t.db"
        self.ledger = pathlib.Path(self.tmp.name) / "ledger.tsv"
        conn = store.db_connect(self.db)
        try:
            with conn:
                conn.execute(
                    "INSERT INTO meta (key, value) VALUES "
                    "('ledger_header', ?)",
                    ("Date\tType\tCompany/Contact\tRole\tChannel\t"
                     "Outcome\tNote",))
        finally:
            conn.close()

    def tearDown(self):
        self.tmp.cleanup()

    def submit(self, date, company, role, note):
        store.log_event(
            self.db, date, "Job Application", company, role,
            "Company Portal", "Application Submitted", note)

    def rows(self, table):
        conn = store.db_connect(self.db)
        try:
            return conn.execute("SELECT * FROM " + table).fetchall()
        finally:
            conn.close()

    def test_url_note_creates_and_attaches_no_url_note_skips(self):
        self.submit("3/1/2026", "Acme", "Data Engineer",
                    "portal https://acme.example/jobs/1001")
        self.submit("3/2/2026", "Acme", "Data Analyst", "no link here")
        res = store.backfill_postings(self.db)
        self.assertEqual(res, {"created": 1, "attached": 1,
                               "skipped_no_url": 1})
        jo = self.rows("job_opening")
        self.assertEqual(len(jo), 1)
        self.assertEqual(jo[0][6], "https://acme.example/jobs/1001")
        apps = self.rows("application")
        self.assertEqual(
            sorted(a[2] for a in apps if a[2] is not None), [jo[0][0]])
        self.assertEqual(len(apps), 2)

    def test_multi_url_note_takes_the_last_url(self):
        self.submit(
            "3/1/2026", "Acme", "Data Engineer",
            "https://www.linkedin.com/jobs/view/123/ "
            "https://acme.example/jobs/1001")
        res = store.backfill_postings(self.db)
        self.assertEqual(res, {"created": 1, "attached": 1,
                               "skipped_no_url": 0})
        jo = self.rows("job_opening")
        self.assertEqual(jo[0][6], "https://acme.example/jobs/1001")

    def test_second_run_creates_nothing(self):
        self.submit("3/1/2026", "Acme", "Data Engineer",
                    "portal https://acme.example/jobs/1001")
        first = store.backfill_postings(self.db)
        self.assertEqual(first, {"created": 1, "attached": 1,
                                 "skipped_no_url": 0})
        second = store.backfill_postings(self.db)
        self.assertEqual(second, {"created": 0, "attached": 0,
                                  "skipped_no_url": 0})
        self.assertEqual(len(self.rows("job_opening")), 1)

    def test_reapply_uses_the_first_event_url(self):
        self.submit("3/1/2026", "Acme", "Data Engineer",
                    "https://acme.example/jobs/1001")
        self.submit("3/5/2026", "Acme", "Data Engineer",
                    "re-applied https://acme.example/jobs/2002")
        res = store.backfill_postings(self.db)
        self.assertEqual(res, {"created": 1, "attached": 1,
                               "skipped_no_url": 0})
        jo = self.rows("job_opening")
        self.assertEqual(len(jo), 1)
        self.assertEqual(jo[0][6], "https://acme.example/jobs/1001")

    def test_ledger_export_byte_stable(self):
        self.submit("3/1/2026", "Acme", "Data Engineer",
                    "portal https://acme.example/jobs/1001")
        self.submit("3/2/2026", "Acme", "Data Analyst", "no link here")
        store.export_ledger(self.db, self.ledger)
        before = self.ledger.read_bytes()
        store.backfill_postings(self.db)
        store.backfill_postings(self.db)
        store.export_ledger(self.db, self.ledger)
        self.assertEqual(self.ledger.read_bytes(), before)

    def test_url_with_trailing_punctuation(self):
        self.submit("3/1/2026", "Acme", "Data Engineer",
                    "see https://acme.example/jobs/1001.")
        res = store.backfill_postings(self.db)
        self.assertEqual(res, {"created": 1, "attached": 1,
                               "skipped_no_url": 0})
        jo = self.rows("job_opening")
        self.assertEqual(jo[0][6], "https://acme.example/jobs/1001")


if __name__ == "__main__":
    unittest.main()
