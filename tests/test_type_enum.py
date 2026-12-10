import pathlib
import tempfile
import unittest

import scripts.store as store
from tests import helpers


class TestTypeGate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = pathlib.Path(self.tmp.name) / "t.db"
        store.migrate(self.db, helpers.FIXTURES / "ledger_fixture.tsv",
                      logs_dir=helpers.FIXTURES / "logdir")

    def tearDown(self):
        self.tmp.cleanup()

    def test_valid_bucket_type_accepted(self):
        # A bucket type writes cleanly.
        eid = store.log_event(
            self.db, "1/15/2026", "Application", "Acme", "Data Engineer",
            "Company Portal", "Application Submitted",
            "note", url="https://acme.example/job/1")
        self.assertTrue(eid)

    def test_non_bucket_type_refused(self):
        con = store.db_connect(self.db)
        before = con.execute(
            "SELECT COUNT(*) FROM event WHERE type='Networking/Outreach'"
        ).fetchone()[0]
        con.close()
        with self.assertRaises(ValueError) as cm:
            store.log_event(
                self.db, "1/15/2026", "Networking/Outreach", "Acme",
                "Data Engineer", "Company Portal", "Outreach", "note")
        msg = str(cm.exception)
        # The refusal names the bad value AND teaches where detail goes.
        self.assertIn("Networking/Outreach", msg)
        self.assertIn("--note", msg)
        # Nothing was written on refusal (count unchanged).
        con = store.db_connect(self.db)
        after = con.execute(
            "SELECT COUNT(*) FROM event WHERE type='Networking/Outreach'"
        ).fetchone()[0]
        con.close()
        self.assertEqual(after, before)


class TestNormalizeTypes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = pathlib.Path(self.tmp.name) / "t.db"
        store.migrate(self.db, helpers.FIXTURES / "ledger_fixture.tsv",
                      logs_dir=helpers.FIXTURES / "logdir")

    def tearDown(self):
        self.tmp.cleanup()

    def _snap(self):
        # Every column EXCEPT type and raw_row (the two the migration may
        # touch). raw_row is checked separately: only its index-1 cell may
        # change, and only to the bucket.
        con = store.db_connect(self.db)
        rows = con.execute(
            "SELECT id, date, date_iso, company_key, role, channel, outcome,"
            " note, note_external, url, raw_row FROM event ORDER BY id"
        ).fetchall()
        con.close()
        return rows

    def _raw_cells(self, row):
        return row[-1].split("\t")  # raw_row is the last selected column

    def test_backfill_rewrites_type_label_only(self):
        before = self._snap()
        # Force a known smeared value onto one row so the map has work.
        con = store.db_connect(self.db)
        con.execute("UPDATE event SET type='Job Application' WHERE id=(SELECT MIN(id) FROM event)")
        con.commit(); con.close()
        res = store.normalize_types(self.db)
        self.assertGreaterEqual(res["updated"], 1)
        self.assertEqual(res["refused"], [])
        after = self._snap()
        self.assertEqual(len(before), len(after))
        for b, a in zip(before, after):
            # All columns except raw_row are byte-identical.
            self.assertEqual(b[:-1], a[:-1])
            # raw_row: every cell except index 1 is byte-identical; index 1
            # is now a bucket.
            bc, ac = self._raw_cells(b), self._raw_cells(a)
            self.assertEqual(len(bc), len(ac))
            for i in range(len(bc)):
                if i == 1:
                    self.assertIn(ac[i], store.TYPE_ENUM)
                else:
                    self.assertEqual(bc[i], ac[i])
        con = store.db_connect(self.db)
        bad = con.execute(
            "SELECT COUNT(*) FROM event WHERE type NOT IN (%s)"
            % ",".join("?" * len(store.TYPE_ENUM)),
            tuple(store.TYPE_ENUM)).fetchone()[0]
        con.close()
        self.assertEqual(bad, 0)

    def test_idempotent_second_run_noop(self):
        store.normalize_types(self.db)
        res2 = store.normalize_types(self.db)
        self.assertEqual(res2["updated"], 0)
        self.assertEqual(res2["refused"], [])

    def test_unmapped_type_refused_fails_closed(self):
        con = store.db_connect(self.db)
        con.execute("UPDATE event SET type='Totally New Smear' WHERE id=(SELECT MIN(id) FROM event)")
        con.commit(); con.close()
        with self.assertRaises(ValueError) as cm:
            store.normalize_types(self.db)
        self.assertIn("Totally New Smear", str(cm.exception))
        # Nothing written on refusal: the smeared value is still there.
        con = store.db_connect(self.db)
        still = con.execute(
            "SELECT COUNT(*) FROM event WHERE type='Totally New Smear'").fetchone()[0]
        con.close()
        self.assertEqual(still, 1)

    def test_same_bucket_collision_fixes_each_row(self):
        # Two smear values that map to the SAME bucket (Profile Update and
        # Resume Update both -> Materials). Each row's raw_row cell must end
        # on the bucket, not on the other smear key.
        con = store.db_connect(self.db)
        con.execute("UPDATE event SET type='Profile Update' WHERE id=(SELECT MIN(id) FROM event)")
        con.execute("UPDATE event SET type='Resume Update'  WHERE id=(SELECT MIN(id) FROM event)+1")
        con.commit()
        # Set each row's raw_row cell to match its (smeared) type, as migrate
        # and log_event write them in agreement.
        for old in ("Profile Update", "Resume Update"):
            for (rid, rr) in con.execute(
                    "SELECT id, raw_row FROM event WHERE type = ?", (old,)).fetchall():
                cells = rr.split("\t")
                cells[1] = old
                con.execute("UPDATE event SET raw_row = ? WHERE id = ?",
                            ("\t".join(cells), rid))
        con.commit(); con.close()
        res = store.normalize_types(self.db)
        self.assertEqual(res["refused"], [])
        con = store.db_connect(self.db)
        for r in con.execute(
                "SELECT id, type, raw_row FROM event WHERE type = 'Materials'"):
            self.assertIn(r[2].split("\t")[1], store.TYPE_ENUM)
        con.close()


class TestLedgerTypePhrase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = pathlib.Path(self.tmp.name) / "t.db"
        store.migrate(self.db, helpers.FIXTURES / "ledger_fixture.tsv",
                      logs_dir=helpers.FIXTURES / "logdir")
        # Normalize so every row is on a bucket, then export.
        store.normalize_types(self.db)
        self.out = pathlib.Path(self.tmp.name) / "ledger.tsv"
        store.export_ledger(self.db, self.out)

    def tearDown(self):
        self.tmp.cleanup()

    def test_activity_type_is_phrase_not_token(self):
        lines = self.out.read_text().splitlines()
        body = lines[1:]  # skip header
        self.assertTrue(body)
        for line in body:
            cols = line.split("\t")
            self.assertEqual(len(cols), 7)
            at = cols[1]
            # The Activity Type column is a phrase from TYPE_PHRASE, never a raw token.
            self.assertIn(at, set(store.TYPE_PHRASE.values()))

    def test_correction_rows_still_excluded(self):
        # Pre-existing behavior: correction rows are not in the export.
        text = self.out.read_text()
        self.assertNotIn("Record correction", text)
        self.assertNotIn("Store Correction", text)
