# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the pinned fetcher's network and local Git command forms."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scripts.product import ROOT


class KernelGit(unittest.TestCase):
    def test_tip_advance_and_unrelated_pin(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo, cache = root / "upstream", root / "mirror"
            env = dict(os.environ, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)

            def git(*args, cwd=repo):
                return subprocess.check_output(
                    ["git", "-c", "user.name=Test", "-c", "user.email=test@example.org", *args],
                    cwd=cwd, env=env, text=True).strip()

            def fetch(pin, *args, cwd=root, check=True):
                return subprocess.run(
                    [sys.executable, "-B", ROOT / "scripts/kernel_git.py", "kernel", pin, *args],
                    cwd=cwd, env=env, capture_output=True, check=check)

            git("init", "-q", "-b", "kernel", repo, cwd=root)
            git("commit", "--allow-empty", "-qm", "pin")
            pin = git("rev-parse", "HEAD")
            git("branch", "other")
            git("commit", "--allow-empty", "-qm", "tip")
            fetch(pin, "clone", "--bare", "--mirror", repo.as_uri(), cache, "--progress")
            self.assertEqual(git("branch", "--format=%(refname:short)", cwd=cache), "kernel")
            self.assertEqual(git("rev-list", "--count", "--all", cwd=cache), "1")

            update = ["fetch", "-f", "--progress", repo.as_uri(),
                      "refs/heads/*:refs/heads/*", "refs/tags/*:refs/tags/*"]
            fetch(pin, *update, cwd=cache)
            self.assertEqual(git("branch", "--contains", pin, "--list", "kernel",
                                 cwd=cache), "* kernel")
            fetch(pin, "clone", "-n", "-s", cache, root / "checkout")
            fetch(pin, "checkout", "--detach", pin, cwd=root / "checkout")
            self.assertEqual(git("rev-parse", "HEAD", cwd=root / "checkout"), pin)
            git("switch", "-q", "other")
            git("commit", "--allow-empty", "-qm", "unrelated")
            result = fetch(git("rev-parse", "HEAD"), *update, cwd=cache, check=False)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"not found on kernel", result.stderr)
