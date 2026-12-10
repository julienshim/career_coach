import pathlib
import tempfile
import unittest

import scripts.store as store
from tests import helpers


class TestMigrate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = pathlib.Path(self.tmp.name) / "t.db"

    def tearDown(self):
        self.tmp.cleanup()

    def test_migrate_counts(self):
        counts = store.migrate(self.db, helpers.FIXTURES / "ledger_fixture.tsv")
        self.assertEqual(counts["events"], 10)
        # the four fixture pairs with a status-setting event
        self.assertEqual(counts["applications"], 4)
        self.assertNotIn("threads", counts)

    def test_fields_and_dates(self):
        store.migrate(self.db, helpers.FIXTURES / "ledger_fixture.tsv")
        conn = store.db_connect(self.db)
        row = conn.execute(
            "SELECT date, date_iso, type, company_key, role, channel, "
            "outcome, note FROM event WHERE id = 1"
        ).fetchone()
        self.assertEqual(
            row,
            ("3/1/2026", "2026-03-01", "Job Application", "Acme",
             "Data Pipeline Engineer", "Company Portal", "Application Submitted",
             "portal, req #1001"),
        )

    def test_quoting_variants_parse(self):
        store.migrate(self.db, helpers.FIXTURES / "ledger_fixture.tsv")
        conn = store.db_connect(self.db)
        notes = dict(conn.execute("SELECT id, note FROM event").fetchall())
        # r2: gratuitously quoted field, no trigger char
        self.assertEqual(notes[2], "Submitted via Greenhouse | https://acme.example/jobs/1002")
        # r3: empty note
        self.assertEqual(notes[3], "")
        # r4: unquoted field containing double-quotes
        self.assertEqual(notes[4], 'screen set; recruiter said "strong fit"')
        # r5: quoted field with internal doubled quotes
        self.assertEqual(notes[5], 'panel feedback: "would move forward," per notes')

    def test_raw_rows_preserved_verbatim(self):
        store.migrate(self.db, helpers.FIXTURES / "ledger_fixture.tsv")
        conn = store.db_connect(self.db)
        stored = [r[0] for r in conn.execute("SELECT raw_row FROM event ORDER BY id").fetchall()]
        lines = (helpers.FIXTURES / "ledger_fixture.tsv").read_text().split("\n")
        if lines and lines[-1] == "":
            lines.pop()
        self.assertEqual(stored, lines[1:])

    def test_export_ledger_preserves_rows(self):
        # The file-level pin: the export reproduces the stored raw rows in
        # (date_iso, id) order, with the Activity Type column (index 1)
        # rendered as the EDD phrase (TYPE_NORMALIZE -> TYPE_PHRASE).
        # Every other cell is byte-identical to the stored raw_row.
        import scripts.store as s
        store.migrate(self.db, helpers.FIXTURES / "ledger_fixture.tsv")
        conn = store.db_connect(self.db)
        raws = [r[0] for r in conn.execute(
            "SELECT raw_row FROM event "
            "WHERE channel NOT IN ('Record correction','Store Correction') "
            "ORDER BY date_iso, id").fetchall()]
        header = conn.execute(
            "SELECT value FROM meta WHERE key='ledger_header'").fetchone()[0]
        conn.close()
        out = pathlib.Path(self.tmp.name) / "out.tsv"
        store.export_ledger(self.db, out)
        exported = out.read_text().splitlines()
        self.assertEqual(exported[0], header)
        self.assertEqual(len(exported) - 1, len(raws))
        # The export writes each row through format_tsv_row (cells split on
        # tab, re-quoted on write). So: split the stored raw_row into cells,
        # replace only the Activity Type cell (index 1) with the phrase,
        # and re-join through format_tsv_row — the result must equal the
        # exported line byte for byte. Every other cell is untouched.
        for raw, e in zip(raws, exported[1:]):
            cells = raw.split("\t")
            bucket = cells[1]
            if bucket not in s.TYPE_PHRASE:
                bucket = s.TYPE_NORMALIZE.get(bucket, bucket)
            cells[1] = s.TYPE_PHRASE.get(bucket, bucket)
            self.assertEqual(store.format_tsv_row(cells), e)

    def test_export_ledger_orders_backdated_event_by_date(self):
        store.migrate(self.db, helpers.FIXTURES / "ledger_fixture.tsv")
        # a late-confirmed event: dated 3/9, logged after the 3/10 and 3/11 rows
        store.log_event(
            self.db, "3/9/2026", "Application", "Globex", "Data Engineer",
            "Company Portal", "Application Submitted", "late-confirmed submission",
        )
        out = pathlib.Path(self.tmp.name) / "backdated.tsv"
        store.export_ledger(self.db, out)
        lines = out.read_text().splitlines()
        idx = [i for i, l in enumerate(lines) if l.startswith("3/9/2026")][0]
        self.assertTrue(lines[idx - 1].startswith("3/6/2026"))
        self.assertTrue(lines[idx + 1].startswith("3/10/2026"))
        self.assertTrue(lines[-1].startswith("3/11/2026"))

    def test_refuses_nonempty_db(self):
        store.migrate(self.db, helpers.FIXTURES / "ledger_fixture.tsv")
        with self.assertRaises(ValueError):
            store.migrate(self.db, helpers.FIXTURES / "ledger_fixture.tsv")


if __name__ == "__main__":
    unittest.main()
