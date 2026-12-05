"""Tests of the local qualification; run with python -m unittest discover -s Scripts -p test_qualify.py."""
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest


def git(root, *args):
    return subprocess.run(
        ["git", "-C", str(root), "-c", "user.name=Test", "-c", "user.email=test@example.com", *args],
        capture_output=True, text=True, encoding="utf-8", check=True,
    ).stdout.strip()


class QualifyTests(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location("qualify", Path(__file__).with_name("qualify.py"))
        self.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.module)
        self.temp = tempfile.TemporaryDirectory(prefix="agents-qualify-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "agents"
        self.root.mkdir()
        git(self.root, "init", "--quiet", "--initial-branch", "main")
        self.write(self.module.MANIFEST, {"name": "mnemic", "version": "1.2.0"})
        self.write_text("plugins/mnemic/skills/mql/SKILL.md", "# MQL\n")
        self.write_text("README.md", "# Agents\n")
        git(self.root, "add", "--all")
        git(self.root, "commit", "--quiet", "-m", "Start")
        git(self.root, "checkout", "--quiet", "-b", "change")

    def write(self, path, manifest):
        self.write_text(path, json.dumps(manifest, indent=2) + "\n")

    def write_text(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def commit(self):
        git(self.root, "add", "--all")
        git(self.root, "commit", "--quiet", "-m", "Change")

    def test_a_change_under_plugins_without_a_new_version_is_refused(self):
        self.write_text("plugins/mnemic/skills/mql/SKILL.md", "# MQL\n\nA pitfall.\n")
        self.commit()
        problem = self.module.plugin_version_problem(self.root, "main")
        self.assertIsNotNone(problem)
        self.assertIn("still holds version 1.2.0", problem)

    def test_a_change_under_plugins_with_a_new_version_passes(self):
        self.write_text("plugins/mnemic/skills/mql/SKILL.md", "# MQL\n\nA pitfall.\n")
        self.write(self.module.MANIFEST, {"name": "mnemic", "version": "1.2.1"})
        self.commit()
        self.assertIsNone(self.module.plugin_version_problem(self.root, "main"))

    def test_a_change_outside_plugins_needs_no_new_version(self):
        self.write_text("README.md", "# Agents\n\nMore.\n")
        self.commit()
        self.assertIsNone(self.module.plugin_version_problem(self.root, "main"))

    def test_the_manual_must_be_pinned_on_docs_main(self):
        docs = Path(self.temp.name) / "docs"
        docs.mkdir()
        git(docs, "init", "--quiet", "--initial-branch", "main")
        (docs / "README.md").write_text("# Manual\n", encoding="utf-8")
        git(docs, "add", "--all")
        git(docs, "commit", "--quiet", "-m", "Manual")
        on_main = git(docs, "rev-parse", "HEAD")
        git(docs, "checkout", "--quiet", "-b", "draft")
        (docs / "draft.md").write_text("# Draft\n", encoding="utf-8")
        git(docs, "add", "--all")
        git(docs, "commit", "--quiet", "-m", "Draft")
        off_main = git(docs, "rev-parse", "HEAD")
        reference = self.root / self.module.REFERENCE
        subprocess.run(["git", "clone", "--quiet", str(docs), str(reference)], check=True)
        git(reference, "checkout", "--quiet", on_main)
        self.assertIsNone(self.module.manual_pin_problem(self.root, fetch=False))
        git(reference, "fetch", "--quiet", "origin", "draft")
        git(reference, "checkout", "--quiet", off_main)
        problem = self.module.manual_pin_problem(self.root, fetch=False)
        self.assertIsNotNone(problem)
        self.assertIn("not on mnemic/docs main", problem)


if __name__ == "__main__":
    unittest.main()
