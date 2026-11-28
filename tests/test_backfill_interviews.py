"""The one-shot backfill-interviews op: the interview table is filled by
deriving the round rows from the interview-type events (type Interview or
Assessment, linked to an application) — the skip set (Outreach; Other only
for type Interview), the round numbering (a new round starts on a
terminal-state event that follows a round that already reached a terminal
state), and the per-round kind / status / scheduled_at derivation. The op
touches only the interview table, never the events, so the ledger's export
stays byte-stable; the upsert converges (same status: no-op, different
status: update), so a second run creates nothing."""
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

import scripts.store as store


class TestBackfillInterviews(unittest.TestCase):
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

    def ev(self, date, etype, company, role, channel, outcome, note=""):
        store.log_event(
            self.db, date, etype, company, role, channel, outcome, note)

    def interview_rows(self):
        conn = store.db_connect(self.db)
        try:
            rows = conn.execute(
                "SELECT application_id, round, kind, scheduled_at, status "
                "FROM interview ORDER BY application_id, round").fetchall()
        finally:
            conn.close()
        return [dict(zip(("application_id", "round", "kind",
                          "scheduled_at", "status"), r)) for r in rows]

    # -- Task 1: the kind enum -------------------------------------------

    def test_assessment_kind_in_enum(self):
        self.assertIn("assessment", store.INTERVIEW_KINDS)

    def test_interview_op_accepts_assessment_kind(self):
        self.ev("3/1/2026", "Job Application", "Acme", "Data Engineer",
                "Company Portal", "Application Submitted", "applied")
        conn = store.db_connect(self.db)
        try:
            app_id = conn.execute(
                "SELECT id FROM application").fetchone()[0]
        finally:
            conn.close()
        rowid = store.interview(self.db, app_id, "Round 1",
                                kind="assessment")
        self.assertIsNotNone(rowid)
        rows = self.interview_rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["kind"], "assessment")

    def test_cli_parser_accepts_assessment_kind(self):
        # The interview subparser's --kind choices come from
        # INTERVIEW_KINDS; parse the real command line end to end and
        # drive it against the fixture db (a rejected kind would exit 2).
        self.ev("3/1/2026", "Job Application", "Acme", "Data Engineer",
                "Company Portal", "Application Submitted", "applied")
        conn = store.db_connect(self.db)
        try:
            app_id = conn.execute(
                "SELECT id FROM application").fetchone()[0]
        finally:
            conn.close()
        out = subprocess.run(
            [sys.executable,
             pathlib.Path(store.__file__).with_name("store.py"),
             "interview", "--db", str(self.db),
             "--application-id", str(app_id), "--round", "Round 1",
             "--kind", "assessment"],
            capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)

    # -- the round derivation ---------------------------------------------

    def test_two_events_scheduled_then_held_one_round(self):
        self.ev("3/1/2026", "Job Application", "Acme", "Data Engineer",
                "Company Portal", "Application Submitted", "applied")
        self.ev("3/2/2026", "Interview", "Acme", "Data Engineer",
                "Video", "Interview Scheduled", "screen set")
        self.ev("3/5/2026", "Interview", "Acme", "Data Engineer",
                "Video", "Interview Held", "held the screen")
        res = store.backfill_interviews(self.db)
        self.assertEqual(res, {"created": 1, "updated": 0, "skipped": 0})
        rows = self.interview_rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["round"], "Round 1")
        self.assertEqual(rows[0]["status"], "held")
        self.assertEqual(rows[0]["kind"], "technical")
        self.assertEqual(rows[0]["scheduled_at"], "2026-03-02")

    def test_held_then_not_selected_status_failed(self):
        # The Not Selected (failed) event ends the round that was held —
        # a rejection is the round's outcome, not a new round (only a
        # held/passed event following a terminal round starts one).
        self.ev("3/1/2026", "Job Application", "Acme", "Data Engineer",
                "Company Portal", "Application Submitted", "applied")
        self.ev("3/3/2026", "Interview", "Acme", "Data Engineer",
                "Video", "Interview Held", "held")
        self.ev("3/8/2026", "Interview", "Acme", "Data Engineer",
                "Email", "Not Selected", "no")
        res = store.backfill_interviews(self.db)
        self.assertEqual(res, {"created": 1, "updated": 0, "skipped": 0})
        rows = self.interview_rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["round"], "Round 1")
        self.assertEqual(rows[0]["status"], "failed")

    def test_assessment_event_other_outcome_is_a_round(self):
        self.ev("3/1/2026", "Job Application", "Acme", "Data Engineer",
                "Company Portal", "Application Submitted", "applied")
        self.ev("3/4/2026", "Assessment", "Acme", "Data Engineer",
                "Email", "Other", "SQL assessment part 1 of 2 completed")
        res = store.backfill_interviews(self.db)
        self.assertEqual(res, {"created": 1, "updated": 0, "skipped": 0})
        rows = self.interview_rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["kind"], "assessment")
        self.assertEqual(rows[0]["status"], "held")

    def test_outreach_event_creates_no_round(self):
        self.ev("3/1/2026", "Job Application", "Acme", "Data Engineer",
                "Company Portal", "Application Submitted", "applied")
        self.ev("3/2/2026", "Interview", "Acme", "Data Engineer",
                "Email", "Outreach", "reach out")
        res = store.backfill_interviews(self.db)
        self.assertEqual(res, {"created": 0, "updated": 0, "skipped": 0})
        self.assertEqual(self.interview_rows(), [])

    def test_second_run_creates_nothing(self):
        self.ev("3/1/2026", "Job Application", "Acme", "Data Engineer",
                "Company Portal", "Application Submitted", "applied")
        self.ev("3/2/2026", "Interview", "Acme", "Data Engineer",
                "Video", "Interview Scheduled", "screen set")
        self.ev("3/5/2026", "Interview", "Acme", "Data Engineer",
                "Video", "Interview Held", "held the screen")
        first = store.backfill_interviews(self.db)
        self.assertEqual(first, {"created": 1, "updated": 0, "skipped": 0})
        second = store.backfill_interviews(self.db)
        # 0 creates, 0 updates: the round already matches. The third
        # counter is the no-op count (rows present with matching status),
        # not a per-event skip.
        self.assertEqual(second, {"created": 0, "updated": 0, "skipped": 1})
        self.assertEqual(len(self.interview_rows()), 1)

    def test_rerun_after_status_change_converges_by_update(self):
        # A live hat run moved the round forward (set-interview); the
        # re-run must converge (update), not refuse.
        self.ev("3/1/2026", "Job Application", "Acme", "Data Engineer",
                "Company Portal", "Application Submitted", "applied")
        self.ev("3/2/2026", "Interview", "Acme", "Data Engineer",
                "Video", "Interview Scheduled", "screen set")
        first = store.backfill_interviews(self.db)
        self.assertEqual(first, {"created": 1, "updated": 0, "skipped": 0})
        conn = store.db_connect(self.db)
        try:
            row_id = conn.execute(
                "SELECT id FROM interview").fetchone()[0]
        finally:
            conn.close()
        store.set_interview(self.db, row_id, "held")
        second = store.backfill_interviews(self.db)
        self.assertEqual(second, {"created": 0, "updated": 1, "skipped": 0})
        rows = self.interview_rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "scheduled")

    def test_two_distinct_rounds(self):
        # Round 1: held. Round 2: a re-screen — the round-2 held event
        # (terminal) follows a round already at a terminal state (held),
        # so a new round begins. The scheduled event in between attaches
        # to round 1 without changing its state.
        self.ev("3/1/2026", "Job Application", "Acme", "Data Engineer",
                "Company Portal", "Application Submitted", "applied")
        self.ev("3/2/2026", "Interview", "Acme", "Data Engineer",
                "Video", "Interview Held", "round 1 held")
        self.ev("3/6/2026", "Interview", "Acme", "Data Engineer",
                "Video", "Interview Scheduled", "round 2 set")
        self.ev("3/10/2026", "Interview", "Acme", "Data Engineer",
                "Video", "Interview Held", "round 2 held")
        res = store.backfill_interviews(self.db)
        self.assertEqual(res, {"created": 2, "updated": 0, "skipped": 0})
        rows = self.interview_rows()
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["round"], "Round 1")
        self.assertEqual(rows[0]["status"], "held")
        self.assertEqual(rows[0]["scheduled_at"], "2026-03-02")
        self.assertEqual(rows[1]["round"], "Round 2")
        self.assertEqual(rows[1]["status"], "held")
        # Round 2's scheduled_at is its first STATE-changing event (the
        # held event on 03-10). The 03-06 scheduled event attached to
        # round 1 (it preceded the round-2 held event that triggered the
        # split) without changing round 1's state, so it carries no date
        # into either round.
        self.assertEqual(rows[1]["scheduled_at"], "2026-03-10")

    def test_invite_reschedule_sequence_attaches_to_round_one(self):
        # Interview Invited, Rescheduled, Reschedule Confirmed, Interview
        # Held: the invites/reschedules attach to the current round, a new
        # round begins only when a terminal-state event follows a round
        # that already reached a terminal state.
        self.ev("3/1/2026", "Job Application", "Acme", "Data Engineer",
                "Company Portal", "Application Submitted", "applied")
        self.ev("3/2/2026", "Interview", "Acme", "Data Engineer",
                "Email", "Interview Invited", "round offered")
        self.ev("3/3/2026", "Interview", "Acme", "Data Engineer",
                "Email", "Rescheduled", "moved a day")
        self.ev("3/4/2026", "Interview", "Acme", "Data Engineer",
                "Email", "Reschedule Confirmed", "confirmed")
        self.ev("3/5/2026", "Interview", "Acme", "Data Engineer",
                "Video", "Interview Held", "held")
        res = store.backfill_interviews(self.db)
        self.assertEqual(res, {"created": 1, "updated": 0, "skipped": 0})
        rows = self.interview_rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["round"], "Round 1")
        self.assertEqual(rows[0]["status"], "held")
        self.assertEqual(rows[0]["scheduled_at"], "2026-03-02")

    # -- invariants ---------------------------------------------------------

    def test_ledger_export_byte_stable(self):
        self.ev("3/1/2026", "Job Application", "Acme", "Data Engineer",
                "Company Portal", "Application Submitted", "applied")
        self.ev("3/2/2026", "Interview", "Acme", "Data Engineer",
                "Video", "Interview Scheduled", "screen set")
        self.ev("3/5/2026", "Interview", "Acme", "Data Engineer",
                "Video", "Interview Held", "held the screen")
        store.export_ledger(self.db, self.ledger)
        before = self.ledger.read_bytes()
        store.backfill_interviews(self.db)
        store.backfill_interviews(self.db)
        store.export_ledger(self.db, self.ledger)
        self.assertEqual(self.ledger.read_bytes(), before)

    def test_cli_prints_json_counts(self):
        self.ev("3/1/2026", "Job Application", "Acme", "Data Engineer",
                "Company Portal", "Application Submitted", "applied")
        self.ev("3/2/2026", "Interview", "Acme", "Data Engineer",
                "Video", "Interview Scheduled", "screen set")
        out = subprocess.run(
            [sys.executable,
             pathlib.Path(store.__file__).with_name("store.py"),
             "backfill-interviews", "--db", str(self.db)],
            capture_output=True, text=True, cwd="/")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout),
                         {"created": 1, "updated": 0, "skipped": 0})


if __name__ == "__main__":
    unittest.main()
