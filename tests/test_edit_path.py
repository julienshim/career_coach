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


STANDARDS = helpers.ROOT / "standards" / "STANDARDS.md"
SOURCING = helpers.ROOT / "hats" / "sourcing.md"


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


if __name__ == "__main__":
    unittest.main()
