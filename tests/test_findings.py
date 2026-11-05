import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "dashboard"))


def load_package():
    """Load the plugin root as a package, the way Hermes does, so `from . import findings_store` works."""
    spec = importlib.util.spec_from_file_location(
        "pr_studio_pkg", ROOT / "__init__.py", submodule_search_locations=[str(ROOT)]
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules["pr_studio_pkg"] = module
    spec.loader.exec_module(module)
    return module


HEAD = "a" * 40
GOOD = {"path": "src/app.py", "line": 12, "severity": "high", "body": "Unchecked input reaches the query."}


class StoreCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["PR_STUDIO_DATA_DIR"] = self.tmp.name
        self.pkg = load_package()
        from pr_studio_pkg import findings_store

        self.store = findings_store

    def tearDown(self):
        os.environ.pop("PR_STUDIO_DATA_DIR", None)
        sys.modules.pop("pr_studio_pkg", None)
        sys.modules.pop("pr_studio_pkg.findings_store", None)
        self.tmp.cleanup()

    def call(self, **over):
        args = {"repo": "o/r", "number": 5, "head_sha": HEAD, "summary": "Adds a thing.", "verdict": "issues", "findings": [GOOD]}
        args.update(over)
        return json.loads(self.pkg.submit_findings(args))


class ToolBehaviour(StoreCase):
    def test_saves_findings_and_reports_nothing_was_posted(self):
        out = self.call()
        self.assertTrue(out["ok"])
        self.assertEqual(out["saved"], 1)
        self.assertIn("Nothing was posted", out["note"])
        rec = self.store.get("o/r", 5)
        self.assertEqual(rec["findings"][0]["id"], "f1")
        self.assertEqual(rec["findings"][0]["side"], "RIGHT")
        self.assertEqual(rec["head"], HEAD)

    def test_clean_review_has_no_findings(self):
        out = self.call(verdict="clean", findings=[])
        self.assertTrue(out["ok"])
        self.assertEqual(self.store.summary()["o/r#5"]["verdict"], "clean")

    def test_verdict_defaults_from_findings(self):
        self.call(verdict=None)
        self.assertEqual(self.store.get("o/r", 5)["verdict"], "issues")

    def test_inconsistent_verdicts_are_rejected(self):
        self.assertIn("error", self.call(verdict="clean"))
        self.assertIn("error", self.call(verdict="issues", findings=[]))
        self.assertIsNone(self.store.get("o/r", 5))

    def test_bad_input_returns_error_json_and_stores_nothing(self):
        bad = [
            {"repo": "not a repo"},
            {"number": 0},
            {"number": "5"},
            {"head_sha": "abc"},
            {"findings": [{**GOOD, "path": "../../etc/passwd"}]},
            {"findings": [{**GOOD, "path": "/etc/passwd"}]},
            {"findings": [{**GOOD, "line": 0}]},
            {"findings": [{**GOOD, "line": True}]},
            {"findings": [{**GOOD, "severity": "scary"}]},
            {"findings": [{**GOOD, "body": ""}]},
            {"findings": [{**GOOD, "body": "x" * 2001}]},
            {"findings": [GOOD] * 51},
        ]
        for over in bad:
            self.assertIn("error", self.call(**over), over)
        self.assertEqual(self.store.summary(), {})

    def test_new_submission_replaces_the_old_review(self):
        self.call()
        self.call(findings=[{**GOOD, "line": 99}, {**GOOD, "line": 100}])
        self.assertEqual([f["line"] for f in self.store.get("o/r", 5)["findings"]], [99, 100])

    def test_dismiss_one_then_all(self):
        self.call(findings=[GOOD, {**GOOD, "line": 20}])
        rec = self.store.dismiss("o/r", 5, ["f1"])
        self.assertEqual([f["id"] for f in rec["findings"]], ["f2"])
        self.assertIsNone(self.store.dismiss("o/r", 5, ["f2"]))
        self.assertEqual(self.store.summary(), {})

    def test_tool_never_touches_github(self):
        src = (ROOT / "__init__.py").read_text() + (ROOT / "findings_store.py").read_text()
        for needle in ("subprocess", "requests", "urllib", "http", "socket"):
            self.assertNotIn(needle, src)

    def test_register_declares_one_tool(self):
        calls = []

        class Ctx:
            def register_tool(self, **kw):
                calls.append(kw)

        self.pkg.register(Ctx())
        self.assertEqual([c["name"] for c in calls], ["pr_studio_submit_findings"])
        self.assertEqual(calls[0]["schema"]["name"], "pr_studio_submit_findings")


class ApiRoutes(StoreCase):
    def test_routes_read_what_the_tool_wrote(self):
        import plugin_api as p

        self.call(findings=[GOOD, {**GOOD, "line": 20}])
        self.assertEqual(len(p.findings("o/r", 5)["review"]["findings"]), 2)
        self.assertEqual(p.findings_summary()["items"]["o/r#5"]["high"], 2)
        left = p.findings_dismiss({"repo": "o/r", "number": 5, "ids": ["f1"]})["review"]
        self.assertEqual(len(left["findings"]), 1)
        self.assertIsNone(p.findings_dismiss({"repo": "o/r", "number": 5})["review"])
        self.assertIsNone(p.findings("o/r", 5)["review"])

    def test_dismiss_rejects_bad_ids(self):
        import plugin_api as p
        from fastapi import HTTPException

        with self.assertRaises(HTTPException):
            p.findings_dismiss({"repo": "o/r", "number": 5, "ids": "f1"})


if __name__ == "__main__":
    unittest.main()
