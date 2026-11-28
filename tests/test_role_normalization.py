"""upsert_application normalizes the role string (strip) before the key
lookup and the insert — the same rule the event path's _find_application
/ _resolve_application already apply. Whitespace drift is not a new
application."""
import pathlib
import tempfile
import unittest

import scripts.store as store


class TestRoleNormalization(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = pathlib.Path(self.tmp.name) / "t.db"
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
        store.upsert_company(self.db, "Acme")

    def tearDown(self):
        self.tmp.cleanup()

    def test_trailing_space_reuses_existing(self):
        """A role with a trailing space reuses the application created
        with the clean role (no second row)."""
        id1 = store.upsert_application(self.db, "Acme", "Data Engineer")
        id2 = store.upsert_application(self.db, "Acme", "Data Engineer ")
        self.assertEqual(id1, id2)
        conn = store.db_connect(self.db)
        try:
            n = conn.execute(
                "SELECT COUNT(*) FROM application WHERE company_id = "
                "(SELECT id FROM company WHERE name = 'Acme')").fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(n, 1)

    def test_leading_space_reuses_existing(self):
        id1 = store.upsert_application(self.db, "Acme", "Data Engineer")
        id2 = store.upsert_application(self.db, "Acme", " Data Engineer")
        self.assertEqual(id1, id2)

    def test_double_internal_space_is_new_role(self):
        """Internal whitespace is NOT collapsed (the event path's TRIM
        rule only strips the ends). 'Data  Engineer' (double space) is a
        different role from 'Data Engineer'."""
        id1 = store.upsert_application(self.db, "Acme", "Data Engineer")
        id2 = store.upsert_application(self.db, "Acme", "Data  Engineer")
        self.assertNotEqual(id1, id2)

    def test_stored_role_is_stripped(self):
        """The stored role is the stripped form, even if the caller
        passed extra whitespace."""
        store.upsert_application(self.db, "Acme", "  Data Engineer  ")
        conn = store.db_connect(self.db)
        try:
            role = conn.execute(
                "SELECT role FROM application WHERE company_id = "
                "(SELECT id FROM company WHERE name = 'Acme')").fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(role, "Data Engineer")

    def test_different_roles_stay_distinct(self):
        id1 = store.upsert_application(self.db, "Acme", "Data Engineer")
        id2 = store.upsert_application(self.db, "Acme", "Senior Data Engineer")
        self.assertNotEqual(id1, id2)


if __name__ == "__main__":
    unittest.main()
