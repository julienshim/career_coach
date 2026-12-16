import pathlib
import tempfile
import unittest

import scripts.store as store
from tests import helpers


class _EditBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = pathlib.Path(self.tmp.name) / "t.db"
        store.migrate(self.db, helpers.FIXTURES / "ledger_fixture.tsv",
                      logs_dir=helpers.FIXTURES / "logdir")
        # 'Umbrella' is not in the fixture, so the export filter is clean.
        self.eid = store.log_event(
            self.db, "1/20/2026", "Outreach", "Umbrella", "Data Engineer",
            "Company Portal", "Other", "a contact event",
            note_external="the third-party-safe line")

    def tearDown(self):
        self.tmp.cleanup()

    def _row(self):
        con = store.db_connect(self.db)
        r = con.execute(
            "SELECT date, type, company_key, role, channel, outcome, note, "
            "note_external, url, raw_row FROM event WHERE id=?",
            (self.eid,)).fetchone()
        con.close()
        return r

    def _ledger_line(self):
        out = pathlib.Path(self.tmp.name) / "ledger.tsv"
        store.export_ledger(self.db, out)
        lines = [ln for ln in out.read_text().splitlines()
                 if "\tUmbrella\t" in ln]
        return lines[0] if lines else None


class TestUpdateEvent(_EditBase):
    def test_update_role_changes_the_row_and_rebuilds_raw_row(self):
        changed = store.update_event(self.db, self.eid, role="Data Scientist")
        self.assertEqual(changed, ["role"])
        row = self._row()
        self.assertEqual(row[3], "Data Scientist")
        # raw_role rebuilt: the Role cell (index 3) is the new value.
        self.assertEqual(row[9].split("\t")[3], "Data Scientist")

    def test_update_no_fields_is_a_noop(self):
        changed = store.update_event(self.db, self.eid)
        self.assertEqual(changed, [])
        # The row is byte-identical (no field touched, raw_row untouched).
        row = self._row()
        self.assertEqual(row[3], "Data Engineer")

    def test_update_note_rebuilds_raw_row_from_note_external(self):
        # Editing note_external changes the ledger line (the raw_row is
        # generated from note_external + url), the way log_event builds it.
        changed = store.update_event(
            self.db, self.eid, note_external="the corrected safe line")
        self.assertIn("note_external", changed)
        row = self._row()
        self.assertEqual(row[9].split("\t")[6], "the corrected safe line")

    def test_update_refuses_pii_in_new_value_nothing_written(self):
        row_before = self._row()
        with self.assertRaises(ValueError):
            store.update_event(
                self.db, self.eid, note="call me at 415-555-0142")
        row_after = self._row()
        self.assertEqual(row_before, row_after)  # nothing written on refusal

    def test_update_refuses_unknown_outcome(self):
        row_before = self._row()
        with self.assertRaises(ValueError):
            store.update_event(self.db, self.eid, outcome="Bogus")
        row_after = self._row()
        self.assertEqual(row_before, row_after)

    def test_update_refuses_non_bucket_type(self):
        row_before = self._row()
        with self.assertRaises(ValueError):
            store.update_event(self.db, self.eid, etype="Networking/Outreach")
        row_after = self._row()
        self.assertEqual(row_before, row_after)

    def test_update_ledger_shows_edited_value_no_correction_row(self):
        # The whole point: the edit shows in the ledger directly, no
        # correction row, no directive, no flag.
        store.update_event(self.db, self.eid, role="Data Scientist")
        line = self._ledger_line()
        self.assertEqual(line.split("\t")[3], "Data Scientist")


class TestDeleteEvent(_EditBase):
    def test_delete_removes_the_row_and_returns_it(self):
        deleted = store.delete_event(self.db, self.eid)
        # Returns the deleted row's (id, date, company_key, role) for the
        # caller to log.
        self.assertEqual(deleted[0], self.eid)
        con = store.db_connect(self.db)
        n = con.execute(
            "SELECT COUNT(*) FROM event WHERE id=?", (self.eid,)).fetchone()[0]
        con.close()
        self.assertEqual(n, 0)  # the row is gone

    def test_delete_refuses_missing_id(self):
        with self.assertRaises(ValueError):
            store.delete_event(self.db, 999999)


class TestUpdateEventRelinks(_EditBase):
    """update_event re-resolves the application link when the company or
    role changes. An event edited to a new company must not keep its old
    application link: the link and the company must not be able to drift
    apart. The re-resolution is the same _event_application the log path
    uses, so the link is derived from the new (company, role) exactly as a
    fresh log would derive it. An edit that touches neither company nor
    role leaves the link untouched."""

    def _link(self, eid):
        con = store.db_connect(self.db)
        r = con.execute(
            "SELECT application_id, company_key FROM event WHERE id=?",
            (eid,)).fetchone()
        con.close()
        return r

    def _app_company(self, app_id):
        if app_id is None:
            return None
        con = store.db_connect(self.db)
        r = con.execute(
            "SELECT c.name FROM application a "
            "JOIN company c ON c.id = a.company_id WHERE a.id = ?",
            (app_id,)).fetchone()
        con.close()
        return r[0] if r else None

    def _app_id(self, company, role):
        con = store.db_connect(self.db)
        r = con.execute(
            "SELECT a.id FROM application a "
            "JOIN company c ON c.id = a.company_id "
            "WHERE LOWER(c.name) = LOWER(?) AND a.role = ?",
            (company, role)).fetchone()
        con.close()
        return r[0] if r else None

    def test_update_company_relinks_to_the_new_companys_application(self):
        eid = store.log_event(
            self.db, "1/21/2026", "Application", "Vortex", "Data Engineer",
            "Company Portal", "Application Submitted", "applied to Vortex")
        app_before, key_before = self._link(eid)
        self.assertIsNotNone(app_before)
        self.assertEqual(key_before, "Vortex")
        # Initech / Data Engineer is an existing fixture application. Edit
        # the event's company to it: the link must follow, and company_key
        # with it — a company change that leaves the link behind cannot
        # happen.
        changed = store.update_event(self.db, eid, company="Initech")
        self.assertIn("company", changed)
        app_after, key_after = self._link(eid)
        self.assertEqual(key_after, "Initech")
        self.assertEqual(app_after, self._app_id("Initech", "Data Engineer"))
        self.assertEqual(self._app_company(app_after), "Initech")

    def test_update_role_relinks_to_the_new_roles_application(self):
        a = store.log_event(
            self.db, "1/21/2026", "Application", "Vortex", "Data Engineer",
            "Company Portal", "Application Submitted", "applied to Vortex")
        b = store.log_event(
            self.db, "1/21/2026", "Application", "Vortex", "Data Scientist",
            "Company Portal", "Application Submitted", "applied to Vortex")
        self.assertNotEqual(self._link(a)[0], self._link(b)[0])
        # Edit a's role to b's role: a's link must move to b's application.
        changed = store.update_event(self.db, a, role="Data Scientist")
        self.assertIn("role", changed)
        self.assertEqual(self._link(a)[0], self._link(b)[0])

    def test_update_company_creates_the_application_when_there_is_none(self):
        eid = store.log_event(
            self.db, "1/21/2026", "Application", "Vortex", "Data Engineer",
            "Company Portal", "Application Submitted", "applied to Vortex")
        # "Newco" has no application; the outcome sets a status, so the
        # re-resolution creates one (the same create-or-reuse the log path
        # uses) and links to it.
        changed = store.update_event(self.db, eid, company="Newco")
        self.assertIn("company", changed)
        app_after, _key = self._link(eid)
        self.assertIsNotNone(app_after)
        self.assertEqual(self._app_company(app_after), "Newco")

    def test_update_note_leaves_the_link_untouched(self):
        eid = store.log_event(
            self.db, "1/21/2026", "Application", "Vortex", "Data Engineer",
            "Company Portal", "Application Submitted", "applied to Vortex")
        app_before = self._link(eid)[0]
        changed = store.update_event(self.db, eid, note="a corrected note")
        self.assertEqual(changed, ["note"])
        self.assertEqual(self._link(eid)[0], app_before)


class TestDeleteEventCleansOrphan(_EditBase):
    """delete_event cleans up an application left with no events. Deleting
    an application's last event must not leave the event-less application
    standing (the divergence op's orphan check would flag it). An
    application that still has other events, or other references (an
    interview, contact, document, or interaction row), is kept — deleting it
    would dangle those rows or smear the record."""

    def _app_exists(self, company, role):
        con = store.db_connect(self.db)
        r = con.execute(
            "SELECT 1 FROM application a "
            "JOIN company c ON c.id = a.company_id "
            "WHERE LOWER(c.name) = LOWER(?) AND a.role = ?",
            (company, role)).fetchone()
        con.close()
        return r is not None

    def _app_id_of_event(self, eid):
        con = store.db_connect(self.db)
        r = con.execute("SELECT application_id FROM event WHERE id = ?",
                        (eid,)).fetchone()
        con.close()
        return r[0]

    def test_delete_last_event_cleans_the_application(self):
        eid = store.log_event(
            self.db, "1/21/2026", "Application", "Zephyr", "Data Engineer",
            "Company Portal", "Application Submitted", "applied to Zephyr")
        self.assertTrue(self._app_exists("Zephyr", "Data Engineer"))
        store.delete_event(self.db, eid)
        self.assertFalse(self._app_exists("Zephyr", "Data Engineer"))

    def test_delete_keeps_an_application_that_still_has_events(self):
        e1 = store.log_event(
            self.db, "1/21/2026", "Application", "Zephyr", "Data Engineer",
            "Company Portal", "Application Submitted", "applied to Zephyr")
        store.log_event(
            self.db, "1/22/2026", "Interview", "Zephyr", "Data Engineer",
            "Email", "Interview Invited", "screen set")
        store.delete_event(self.db, e1)
        self.assertTrue(self._app_exists("Zephyr", "Data Engineer"))

    def test_delete_keeps_an_application_with_other_references(self):
        eid = store.log_event(
            self.db, "1/21/2026", "Application", "Zephyr", "Data Engineer",
            "Company Portal", "Application Submitted", "applied to Zephyr")
        app_id = self._app_id_of_event(eid)
        con = store.db_connect(self.db)
        with con:
            con.execute(
                "INSERT INTO interview (application_id, round, status, "
                "created_at, updated_at) VALUES (?, 'Round 1', 'held', ?, ?)",
                (app_id, "2026-01-01", "2026-01-01"))
        con.close()
        store.delete_event(self.db, eid)
        # The interview row still references the application: it is kept,
        # not cascade-deleted (the orphan check surfaces it for review).
        self.assertTrue(self._app_exists("Zephyr", "Data Engineer"))


STANDARDS = helpers.ROOT / "standards" / "STANDARDS.md"
SOURCING = helpers.ROOT / "hats" / "sourcing.md"
INTERVIEW = helpers.ROOT / "hats" / "interview.md"
ARCHITECT = helpers.ROOT / "hats" / "architect.md"


class TestEditPathIsDocumented(unittest.TestCase):
    """The edit path is documented, not code-archaeology: the standards name
    update-event / delete-event as the fix for a wrong row (the way the flip
    prose names the outcome vocabulary), and the sourcing hat names it at the
    run-end moment. A smaller model reaches for the edit because the rule
    names the exact op, not because it remembered to be careful."""

    def test_standards_name_the_edit_path_and_the_narration_contrast(self):
        text = STANDARDS.read_text(encoding="utf-8")
        for token in ("update-event", "delete-event",
                      "Resolve, don't narrate",
                      "edited, not narrated around"):
            self.assertIn(token, text,
                          "edit-path token %r missing from STANDARDS" % token)

    def test_sourcing_hat_names_the_edit_path_at_run_end(self):
        text = SOURCING.read_text(encoding="utf-8")
        for token in ("update-event", "delete-event",
                      "edited, not narrated around"):
            self.assertIn(token, text,
                          "edit-path token %r missing from the sourcing hat"
                          % token)

    def test_correction_machinery_is_gone(self):
        # The correction-directive machinery is gone from the store —
        # the edit path replaces it.
        import scripts.store as s
        for gone in ("export_ledger_malformed", "_parse_correction_directives",
                     "CORRECT_FIELD_INDEX"):
            self.assertFalse(hasattr(s, gone),
                             "removed machinery %r still present" % gone)


class TestRunCloseGateIsDocumented(unittest.TestCase):
    """The run-close divergence gate is stated once in STANDARDS and named at
    the run-end moment of every state-logging hat. The rule is canonical in
    STANDARDS; each state-logging hat names it at its run-end step rather
    than restating it, so the gate does not drift the way a per-hat copy
    does. A smaller model reaches for the gate because the hat line names
    the op, not because it remembered."""

    def test_standards_state_the_run_close_rule_once(self):
        text = STANDARDS.read_text(encoding="utf-8")
        self.assertIn("does not close on a dirty divergence", text,
                      "the run-close divergence rule is missing from STANDARDS")

    def test_interview_hat_names_the_run_close_gate_at_run_end(self):
        text = INTERVIEW.read_text(encoding="utf-8")
        self.assertIn("does not close on a dirty divergence", text,
                      "the interview hat's Log step must name the run-close "
                      "divergence gate")


class TestTrackedFilesAreEvergreen(unittest.TestCase):
    """The evergreen voice is a rule the mechanism enforces, not a habit an
    agent must remember: STANDARDS states it once (a tracked file reads as
    the last update wrote it — the mechanism as it stands, never the incident
    that motivated it) and the architect scan names the post-mortem class it
    looks for (an audit-finding ID, a user row ID). A smaller model writes a
    comment straight because the rule names the forbidden class, not because
    it remembered to be careful."""

    def test_standards_state_the_evergreen_rule(self):
        text = STANDARDS.read_text(encoding="utf-8")
        self.assertIn("evergreen, not a diary", text,
                      "the evergreen voice rule is missing from STANDARDS")

    def test_architect_scan_names_the_postmortem_class(self):
        text = ARCHITECT.read_text(encoding="utf-8")
        for token in ("audit-finding ID", "user row ID"):
            self.assertIn(token, text,
                          "architect step 4 must name the post-mortem class "
                          "(%r)" % token)


if __name__ == "__main__":
    unittest.main()
