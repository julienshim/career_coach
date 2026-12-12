import pathlib
import tempfile
import unittest

import scripts.store as store
from tests import helpers


class _DivergenceBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = pathlib.Path(self.tmp.name) / "t.db"
        store.migrate(self.db, helpers.FIXTURES / "ledger_fixture.tsv",
                      logs_dir=helpers.FIXTURES / "logdir")
        self.qa = pathlib.Path(self.tmp.name) / "QA.md"
        self.cast = pathlib.Path(self.tmp.name) / "strategy.md"
        self.hubs = pathlib.Path(self.tmp.name) / "hubs"
        self.qa.write_text("## Acme\n## Globex\n")
        self.cast.write_text("- Acme\n- Globex\n")
        self.hubs.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def _divergence(self):
        return store.divergence(self.db, self.qa, self.cast,
                                hubs_dir=self.hubs)


class TestHubCheckTightened(_DivergenceBase):
    def test_missing_hub_for_rejected_application_with_a_round_is_drift(self):
        # Log an interview round for Acme, then the rejection. The hub
        # directory does not exist; the tightened check should flag it
        # (a closed application that had a round owes the hub's teardown).
        store.log_event(
            self.db, "1/20/2026", "Interview", "Acme", "Data Engineer",
            "Video Call", "Completed", "recruiter screen held")
        store.log_event(
            self.db, "1/25/2026", "Other", "Acme", "Data Engineer",
            "Company Portal", "Not Selected", "rejected after the screen")
        # The hub for Acme does not exist.
        self.assertFalse((self.hubs / "Acme" / "README.md").exists())
        drift = self._divergence()
        self.assertTrue(
            any("hub" in d and "Acme" in d for d in drift),
            "expected a hub drift finding for the rejected Acme application "
            "(had a round), got: %r" % drift)

    def test_missing_hub_for_no_round_rejection_is_not_drift(self):
        # Log a no-round auto-reject for Acme (resume-only). The hub
        # directory does not exist; the check should NOT flag it (a
        # no-round close has no material — the fit-gap goes to the store).
        store.log_event(
            self.db, "1/25/2026", "Other", "Globex", "Data Engineer",
            "Company Portal", "Not Selected", "resume-only auto-reject")
        drift = self._divergence()
        self.assertFalse(
            any("hub" in d and "Globex" in d for d in drift),
            "unexpected hub drift for a no-round rejection: %r" % drift)

    def test_missing_hub_for_live_application_is_not_drift(self):
        # The fixture has live applications (advanced). No hub directory exists
        # for them; the check should NOT flag them (a round may not be live yet).
        drift = self._divergence()
        self.assertFalse(
            any("hub" in d and "missing" in d for d in drift),
            "unexpected hub-missing drift for live applications: %r" % drift)


if __name__ == "__main__":
    unittest.main()
