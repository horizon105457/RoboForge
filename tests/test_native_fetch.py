# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline publication tests. Only the BitBake transport is substituted."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts import modules
from scripts.native_fetch import NativeFetch, _asset_command


class Publication(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cache = self.root / "downloads"
        self.cache.mkdir()
        self.native = NativeFetch(SimpleNamespace(getVar={"DL_DIR": str(self.cache)}.get))

    def test_git_fast_forward_and_rollback(self):
        # The fixture has no remote, no hooks and no dependency on user identity.
        upstream = self.root / "upstream"
        mirror = self.cache / "git/example.git"
        env = dict(HOME=str(self.root), GIT_CONFIG_NOSYSTEM="1", PATH=os.environ["PATH"])

        def git(*args):
            return subprocess.check_output(["git", "-c", "user.name=Test", "-c",
                                            "user.email=test@example.org", *args],
                                           cwd=self.root, env=env, text=True).strip()

        def commit(text):
            (upstream / "file").write_text(text)
            git("-C", upstream, "add", "file")
            git("-C", upstream, "commit", "-qm", text)
            return git("-C", upstream, "rev-parse", "HEAD")

        def fetch(uri, *, revision, stage):
            return SimpleNamespace(
                download=lambda: git("clone", "-q", "--mirror", upstream, stage / "candidate"),
                localpath=lambda _: stage / "candidate")

        git("init", "-q", "-b", "main", upstream)
        old = commit("old")
        with patch.object(self.native, "_mirror", return_value=mirror), \
                patch.object(self.native, "_fetch", side_effect=fetch), \
                patch.object(self.native, "preview_git") as preview:
            args = ("org/test", "main")
            self.assertIsNone(self.native.local_git(*args, None))
            preview.return_value = old
            self.assertEqual(self.native.fetch_git(*args, None), old)
            # A cached mirror must not run local hooks inside a credentialed session.
            git("--git-dir", mirror, "config", "core.hooksPath", str(self.root))
            (self.root / "reference-transaction").symlink_to("/bin/false")
            preview.return_value = new = commit("new")
            self.assertEqual(self.native.fetch_git(*args, old), old)
            self.assertEqual(self.native.local_git(*args, None), new)
            self.assertEqual(self.native.local_git(*args, old), old)
            self.assertIsNone(self.native.local_git(*args, "a" * 40))
            (upstream / ".gitattributes").write_text("*.bin filter=lfs\n")
            git("-C", upstream, "add", ".gitattributes")
            preview.return_value = commit("unsupported")
            with self.assertRaisesRegex(ValueError, "LFS"):
                self.native.fetch_git(*args, None)
            self.assertEqual(self.native.local_git(*args, None), new)
            git("-C", upstream, "branch", "next")
            git("-C", upstream, "switch", "-q", "next")
            git("-C", upstream, "branch", "-f", "main", old)
            preview.return_value = old
            with self.assertRaises(subprocess.CalledProcessError):
                self.native.fetch_git(*args, None)
            self.assertEqual(self.native.local_git(*args, None), new)
            self.assertIsNone(self.native.local_git("org/test", "next", None))

    def test_release_publication_resumes_without_redownloading(self):
        pin = dict(github="org/test", version="1.0.0", architecture="all", sha256="a" * 64)
        asset = "https://api.github.com/repos/org/test/releases/assets/42"
        name = modules.filename("test", pin)
        receipt = self.cache / (name + ".json")
        stamp = self.cache / (name + ".done")
        payload = self.cache / name
        downloads = []

        def fetch(uri, *, pin, stage):
            done = stage / stamp.name
            method = SimpleNamespace(update_donestamp=lambda *_: done.write_bytes(b"valid"))
            ud = SimpleNamespace(donestamp=str(done), method=method)

            def download():
                downloads.append(uri)
                (stage / name).write_bytes(b"deb")
                method.update_donestamp()

            return SimpleNamespace(ud={uri: ud}, d=None, download=download)

        link = os.link

        def interrupt(src, dst):
            if dst == stamp:
                raise InterruptedError
            link(src, dst)

        with patch.object(self.native, "_fetch", side_effect=fetch), \
                patch.object(self.native, "verify_deb") as verify, \
                patch.object(modules, "verify_identity"):
            with patch("os.link", side_effect=interrupt), self.assertRaises(InterruptedError):
                self.native.fetch_deb("test", pin, asset)
            self.assertTrue(payload.exists())
            self.assertFalse(receipt.exists())
            self.native.fetch_deb("test", pin, asset)
            verify.assert_called_once_with(payload, "test", pin)
            self.assertEqual(stamp.read_bytes(), b"valid")
            self.assertEqual(json.loads(receipt.read_text()), pin)
            with self.assertRaisesRegex(ValueError, "conflicting"):
                self.native.fetch_deb("test", dict(pin, sha256="b" * 64), asset)
            self.assertEqual(payload.read_bytes(), b"deb")
            self.assertEqual(len(downloads), 1)

    def test_reject_unsafe_paths_before_transport(self):
        pin = dict(github="org/test", version="1.0.0", architecture="all", sha256="a" * 64)
        asset = "https://api.github.com/repos/org/test/releases/assets/42"
        link = self.cache / modules.filename("test", pin)
        link.symlink_to(self.root / "absent")
        with patch.object(self.native, "_fetch") as fetch:
            with self.assertRaisesRegex(ValueError, "unsafe"):
                self.native.fetch_deb("test", pin, asset)
            with self.assertRaisesRegex(ValueError, "origin"):
                self.native.fetch_deb("test", pin, asset.replace("org/test", "org/other"))
            fetch.assert_not_called()

    def test_release_command_scope(self):
        args = ["-P", "/tmp", "-O", "/tmp/example.deb.tmp", "--progress=dot", "-v"]
        url = "https://api.github.com/repos/org/test/releases/assets/42"
        command = _asset_command([*args, url])
        self.assertEqual(command[-1], url)
        self.assertNotIn("--location-trusted", command)
        self.assertNotIn("-v", command)
        for bad in (url.replace("https:", "http:"), url.replace("github.com", "example.org"),
                    url + "?test", url.replace("assets", "tags")):
            with self.assertRaises(ValueError):
                _asset_command([*args, bad])
