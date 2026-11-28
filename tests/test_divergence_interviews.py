"""The divergence op's 4th check: an application with one or more
round-state events (the _is_round_event predicate, the same test the
backfill uses) but no interview row is drift — the typed round record
must exist. Non-round events (Outreach; Other for type Interview) never
count; an interview row silences the finding. The check runs
unconditionally (no hubs_dir gate)."""
import pathlib
import tempfile
import unittest

import scripts.store as store


class TestDivergenceInterviews(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = pathlib.Path(self.tmp.name)
        self.db = root / "t.db"
        # the fixture company (Acme) is named in the QA and cast files and
        # has a hub, so the QA / cast / hub checks stay silent: the
        # interview finding is the only one in the result.
        self.qa = root / "qa.md"
        self.qa.write_text("## Acme\n", encoding="utf-8")
        self.cast = root / "cast.md"
        self.cast.write_text("- Acme\n", encoding="utf-8")
        self.hubs = root / "hubs" / "Acme"
        self.hubs.mkdir(parents=True)
        (self.hubs / "README.md").write_text(
            "**Live state (3/5/2026)** — round 1 held\n", encoding="utf-8")
        self.ev("3/1/2026", "Job Application", "Acme", "Data Engineer",
                "Company Portal", "Application Submitted", "applied")

    def tearDown(self):
        self.tmp.cleanup()

    def ev(self, date, etype, company, role, channel, outcome, note=""):
        store.log_event(
            self.db, date, etype, company, role, channel, outcome, note)

    def interview_findings(self):
        d = store.divergence(self.db, self.qa, self.cast, hubs_dir=self.hubs)
        return [x for x in d if x.startswith("interview:")]

    def test_round_event_without_interview_row_is_drift(self):
        self.ev("3/2/2026", "Interview", "Acme", "Data Engineer",
                "Video", "Interview Held", "held the screen")
        findings = self.interview_findings()
        self.assertEqual(len(findings), 1)
        self.assertIn("Acme", findings[0])
        self.assertIn("1 round event", findings[0])

    def test_interview_row_silences_the_finding(self):
        self.ev("3/2/2026", "Interview", "Acme", "Data Engineer",
                "Video", "Interview Held", "held the screen")
        conn = store.db_connect(self.db)
        try:
            app_id = conn.execute(
                "SELECT id FROM application").fetchone()[0]
        finally:
            conn.close()
        store.interview(self.db, app_id, "Round 1")
        self.assertEqual(self.interview_findings(), [])

    def test_outreach_event_is_not_a_round(self):
        self.ev("3/2/2026", "Interview", "Acme", "Data Engineer",
                "Email", "Outreach", "reach out")
        self.assertEqual(self.interview_findings(), [])

    def test_interview_type_other_outcome_is_not_a_round(self):
        self.ev("3/2/2026", "Interview", "Acme", "Data Engineer",
                "Email", "Other", "something else")
        self.assertEqual(self.interview_findings(), [])

    def test_assessment_type_other_outcome_is_a_round(self):
        self.ev("3/2/2026", "Assessment", "Acme", "Data Engineer",
                "Email", "Other", "SQL assessment completed")
        findings = self.interview_findings()
        self.assertEqual(len(findings), 1)
        self.assertIn("Acme", findings[0])

    def test_check_runs_without_hubs_dir(self):
        # not gated on hubs_dir, like the QA and cast checks: the interview
        # finding is present in the raw result when hubs_dir is omitted.
        self.ev("3/2/2026", "Interview", "Acme", "Data Engineer",
                "Video", "Interview Held", "held the screen")
        d = store.divergence(self.db, self.qa, self.cast)
        self.assertTrue(any(x.startswith("interview:") for x in d),
                        "the interview check must run without hubs_dir")

    def test_backfilled_db_has_no_interview_finding(self):
        # the check and the backfill can't disagree: a db the one-shot
        # backfill has run is clean for this check.
        self.ev("3/2/2026", "Interview", "Acme", "Data Engineer",
                "Video", "Interview Held", "held the screen")
        store.backfill_interviews(self.db)
        self.assertEqual(self.interview_findings(), [])


if __name__ == "__main__":
    unittest.main()
