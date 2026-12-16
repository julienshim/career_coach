import pathlib
import re
import shutil
import tempfile
import unittest

import scripts.store as store
from tests import helpers

STATE = helpers.STATE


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


class TestDivergence(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = pathlib.Path(self.tmp.name) / "t.db"
        store.migrate(self.db, helpers.FIXTURES / "ledger_fixture.tsv",
                      logs_dir=helpers.FIXTURES / "logdir")
        # the fixture carries a round-state event (Acme's Completed);
        # the divergence op's interview-rows check needs its typed
        # record, so run the one-shot backfill — the same op that fills
        # it in a real store.
        store.backfill_interviews(self.db)
        self.qa = STATE / "qa_fixture.md"
        self.cast = STATE / "cast_fixture.md"
        self.hubs = STATE / "hubs"

    def tearDown(self):
        self.tmp.cleanup()

    def copy(self, src, name=None):
        dst = pathlib.Path(self.tmp.name) / (name or src.name)
        dst.write_text(src.read_text(), encoding="utf-8")
        return dst

    def test_clean(self):
        d = store.divergence(self.db, self.qa, self.cast, hubs_dir=self.hubs)
        self.assertEqual(d, [])

    def test_missing_qa_section_is_drift(self):
        qa = self.copy(self.qa)
        text = re.sub(r"## Initech.*?\n(?=## |\Z)", "", qa.read_text(), flags=re.S)
        qa.write_text(text)
        d = store.divergence(self.db, qa, self.cast, hubs_dir=self.hubs)
        self.assertEqual(len(d), 1)
        self.assertIn("Initech", d[0])

    def test_missing_qa_file_is_drift_not_crash(self):
        missing = pathlib.Path(self.tmp.name) / "nope.md"
        d = store.divergence(self.db, missing, self.cast, hubs_dir=self.hubs)
        self.assertEqual(len(d), 3)  # Acme, Globex, Initech
        self.assertTrue(all(x.startswith("qa:") for x in d))

    def test_stale_hub_is_drift(self):
        hubs = pathlib.Path(self.tmp.name) / "hubs"
        shutil.copytree(self.hubs, hubs)
        readme = hubs / "Acme" / "README.md"
        readme.write_text(readme.read_text().replace("(3/5/2026)", "(3/1/2026)"))
        d = store.divergence(self.db, self.qa, self.cast, hubs_dir=hubs)
        self.assertEqual(len(d), 1)
        self.assertIn("Acme", d[0])

    def test_hub_without_live_state_line_is_drift(self):
        hubs = pathlib.Path(self.tmp.name) / "hubs"
        shutil.copytree(self.hubs, hubs)
        readme = hubs / "Acme" / "README.md"
        readme.write_text(readme.read_text().split("**Live state")[0])
        d = store.divergence(self.db, self.qa, self.cast, hubs_dir=hubs)
        self.assertEqual(len(d), 1)
        self.assertTrue(d[0].startswith("hub:"))

    def test_unnamed_in_cast_is_drift(self):
        cast = self.copy(self.cast)
        lines = [ln for ln in cast.read_text().split("\n") if "Acme" not in ln]
        cast.write_text("\n".join(lines))
        d = store.divergence(self.db, self.qa, cast, hubs_dir=self.hubs)
        self.assertEqual(len(d), 1)
        self.assertIn("Acme", d[0])

    def test_drifted_names_match_bidirectionally(self):
        # the store keys carry suffixes the narrative names lack
        # ("Acme Inc." vs "Acme", "Initech Labs" vs "Initech"): naming drift
        # is not drift. Only the key sharing no name at all is reported.
        db = pathlib.Path(self.tmp.name) / "drift.db"
        store.migrate(db, helpers.FIXTURES / "ledger_drift_fixture.tsv")
        d = store.divergence(db, STATE / "qa_drift_fixture.md",
                             STATE / "cast_drift_fixture.md")
        self.assertEqual(d, ["qa: no '## ' section naming 'Globex Corp'"])

    def test_missing_cast_file_is_drift(self):
        missing = pathlib.Path(self.tmp.name) / "nope.md"
        d = store.divergence(self.db, self.qa, missing, hubs_dir=self.hubs)
        self.assertEqual(len(d), 1)  # Acme is the only advanced/rejected/closed company
        self.assertIn("Acme", d[0])


class TestCastNamesExtraction(unittest.TestCase):
    """The cast-naming check's name extraction. A grouped line's company
    names are the comma-separated entries after the label ("Closed:",
    "Rejected:", "Submitted, no response as of M/D:"), each with its own
    company—role em-dash and trailing (qualifier) stripped. The extraction
    reads a grouped line by entry: an in-entry company—role em-dash is part
    of the entry, not the list boundary (the line is never truncated at it),
    and a comma inside an entry's parentheses does not split it."""

    def test_grouped_line_with_in_entry_em_dash_is_not_truncated(self):
        line = ("- Submitted, no response as of M/D: "
                "Acme Data Operations (M/D), "
                "Initech Platform — QA Tools (M/D), "
                "Globex Analytics (M/D), "
                "Umbrella Customer Engineering (M/D).")
        names = store._cast_names(line)
        self.assertIn("Acme Data Operations", names)
        self.assertIn("Initech Platform", names)
        self.assertIn("Globex Analytics", names)
        self.assertIn("Umbrella Customer Engineering", names)

    def test_grouped_entries_are_not_shattered_inside_parens(self):
        line = ("- Rejected: Acme Data Engineer (M/D, position filled), "
                "Initech (M/D)")
        names = store._cast_names(line)
        self.assertIn("Acme Data Engineer", names)
        self.assertIn("Initech", names)
        self.assertNotIn("position filled)", names)

    def test_per_company_line_still_yields_the_company(self):
        # a per-company line ("Company — annotation") is unchanged by the
        # grouped-line fix: the name is the part before the em-dash.
        names = store._cast_names("- Acme — Data Pipeline Engineer: rejected 3/5")
        self.assertEqual(names, ["Acme"])


class TestDivergenceLinkIntegrity(unittest.TestCase):
    """The divergence op's link-integrity checks. An event whose
    company_key disagrees with its linked application's company (the link
    and the company have drifted apart), and an application with no events
    (an orphan). Both are store-internal cross-table checks; a clean store
    reports neither, and an informational event with no application link is
    not flagged (the check keys on events WITH a link)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = pathlib.Path(self.tmp.name) / "t.db"
        store.migrate(self.db, helpers.FIXTURES / "ledger_fixture.tsv",
                      logs_dir=helpers.FIXTURES / "logdir")
        self.qa = STATE / "qa_fixture.md"
        self.cast = STATE / "cast_fixture.md"
        self.hubs = STATE / "hubs"

    def tearDown(self):
        self.tmp.cleanup()

    def _divergence(self):
        return store.divergence(self.db, self.qa, self.cast, hubs_dir=self.hubs)

    def _link_findings(self):
        return [x for x in self._divergence() if x.startswith("link:")]

    def _orphan_findings(self):
        return [x for x in self._divergence() if x.startswith("orphan:")]

    def test_clean_store_has_no_link_or_orphan_findings(self):
        # the fixture is internally consistent: no mismatch, no orphan.
        self.assertEqual(self._link_findings(), [])
        self.assertEqual(self._orphan_findings(), [])

    def test_company_mismatch_is_drift(self):
        # An event linked to an application whose company is not the
        # event's company_key — the link and the company have drifted apart.
        # Re-point event 1 (Acme) at the Initech application (app 3, a
        # different company). Acme's app (1) keeps its other events, so this
        # is a pure mismatch, not an orphan.
        con = store.db_connect(self.db)
        with con:
            con.execute("UPDATE event SET application_id = 3 WHERE id = 1")
        con.close()
        link = self._link_findings()
        self.assertTrue(link,
                        "expected a link-mismatch drift finding, got: %r"
                        % self._divergence())
        self.assertTrue(
            any("Acme" in x and "Initech" in x for x in link),
            "the finding should name both companies: %r" % link)

    def test_orphan_application_is_drift(self):
        # An application with no events — an orphan.
        con = store.db_connect(self.db)
        with con:
            con.execute(
                "INSERT INTO application (company_id, role, created_at) "
                "VALUES (1, 'Phantom Role', '2026-01-01')")
        con.close()
        orphan = self._orphan_findings()
        self.assertTrue(orphan,
                        "expected an orphan-application finding, got: %r"
                        % self._divergence())
        self.assertTrue(any("Phantom Role" in x for x in orphan),
                        "the finding should name the orphan: %r" % orphan)

    def test_informational_event_without_application_is_not_mismatch(self):
        # A neutral event for a company with no application has
        # application_id NULL — it must not be flagged as a mismatch (the
        # check keys on events WITH a link). Zorph gets no application
        # (outcome 'Other' sets no status), so no orphan either.
        store.log_event(self.db, "1/20/2026", "Outreach", "Zorph",
                        "Data Engineer", "LinkedIn", "Other",
                        "a contact event, no application yet")
        self.assertEqual(self._link_findings(), [])
        self.assertEqual(self._orphan_findings(), [])


if __name__ == "__main__":
    unittest.main()