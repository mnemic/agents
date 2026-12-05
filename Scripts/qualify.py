"""Qualifies this repository on the maintainer's machine, since nothing runs on GitHub: the portable skill's tests and
its package, the manual pinned at a commit on mnemic/docs main, and a new plugin version for every change under
plugins/. Run it before opening or merging a pull request: python Scripts/qualify.py [--base origin/main]."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
REFERENCE = "plugins/mnemic/skills/mql/references"
MANIFEST = "plugins/mnemic/.claude-plugin/plugin.json"


def git(root, *args, check=True):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8", check=check)


def manual_pin_problem(root, fetch=True):
    """The reason the manual's pin is no commit of mnemic/docs main, or None when it is one."""
    reference = Path(root) / REFERENCE
    if fetch:
        fetched = git(reference, "fetch", "--quiet", "origin", "main", check=False)
        if fetched.returncode != 0:
            return f"{REFERENCE} could not fetch mnemic/docs main: {fetched.stderr.strip()}"
        main = "FETCH_HEAD"
    else:
        main = "origin/main"
    pinned = git(reference, "rev-parse", "HEAD").stdout.strip()
    if git(reference, "merge-base", "--is-ancestor", pinned, main, check=False).returncode != 0:
        return f"{REFERENCE} pins {pinned}, which is not on mnemic/docs main"
    return None


def plugin_version_problem(root, base):
    """The reason a change under plugins/ since base keeps the plugin's version, or None when it moved or nothing
    changed there."""
    if git(root, "diff", "--quiet", f"{base}...HEAD", "--", "plugins", check=False).returncode == 0:
        return None
    old = json.loads(git(root, "show", f"{base}:{MANIFEST}").stdout)["version"]
    new = json.loads((Path(root) / MANIFEST).read_text(encoding="utf-8"))["version"]
    if old == new:
        return f"plugins/ changed since {base} but {MANIFEST} still holds version {new}: an installed plugin receives no change without a new version"
    return None


def skill_package_problem(root):
    """The reason the portable skill's tests or package fail, or None when both pass."""
    tests = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "Scripts", "-p", "test_mql_skill_package.py"], cwd=root
    )
    if tests.returncode != 0:
        return "the portable skill's tests fail"
    with tempfile.TemporaryDirectory(prefix="mql-skill-") as output:
        package = subprocess.run(
            [sys.executable, "Scripts/package_mql_skill.py", "--output-directory", output], cwd=root
        )
    if package.returncode != 0:
        return "the portable skill does not package"
    return None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="origin/main", help="the revision a pull request merges into (default: origin/main)")
    args = parser.parse_args(argv)
    problems = [
        problem
        for problem in (
            skill_package_problem(ROOT),
            manual_pin_problem(ROOT),
            plugin_version_problem(ROOT, args.base),
        )
        if problem is not None
    ]
    for problem in problems:
        print(f"error: {problem}", file=sys.stderr)
    if not problems:
        print("Qualified: the skill tests and packages, the manual is pinned on mnemic/docs main, and the plugin's version follows its changes.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
