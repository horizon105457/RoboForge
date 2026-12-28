# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline publication tests. Only the BitBake transport is substituted."""
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts import modules
from scripts.native_fetch import NativeFetch, _asset_command, git_transport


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

    def test_git_transient_failure_and_retry_limit(self):
        error = subprocess.CompletedProcess([], 128, stderr="RPC failed; curl 92 private detail")
        ref = "a" * 40
        success = subprocess.CompletedProcess([], 0, stdout=ref + "\trefs/heads/main\n")
        with patch("subprocess.run", side_effect=[error, success]) as run, \
                patch("time.sleep") as delay, patch("sys.stderr", new_callable=io.StringIO) as log:
            self.assertEqual(NativeFetch.preview_git("org/test", "main", None), ref)
            self.assertNotIn("private detail", log.getvalue())
            delay.assert_called_once_with(1)
            self.assertEqual(run.call_count, 2)
            self.assertIn("http.followRedirects=false", run.call_args.args[0])
            self.assertEqual(run.call_args.kwargs["env"]["HOME"], "/run/rf")
        with patch("subprocess.run", return_value=error) as run, patch("time.sleep"), \
                patch("sys.stderr", new_callable=io.StringIO), self.assertRaises(subprocess.CalledProcessError):
            git_transport(["fetch", "origin"])
        self.assertEqual(run.call_count, 3)

    def test_git_permanent_failures_are_not_retried(self):
        for message in ("authentication failed", "returned error: 403", "remote branch not found"):
            error = subprocess.CompletedProcess([], 128, stderr=message)
            with patch("subprocess.run", return_value=error) as run, self.assertRaises(subprocess.CalledProcessError):
                git_transport(["clone", "--bare", "https://github.com/org/test.git"])
            run.assert_called_once()

    def test_release_metadata_retry_scope(self):
        # Retried HTTP bodies must not be accumulated in the status pipe.
        def respond(cmd, **kwargs):
            self.assertNotIn("--location", cmd)
            self.assertNotIn("--retry-all-errors", cmd)
            self.assertEqual(cmd[cmd.index("--retry") + 1], "2")
            Path(cmd[cmd.index("--output") + 1]).write_text('{"id":42}')
            return status

        temporary = tempfile.NamedTemporaryFile
        with patch("tempfile.NamedTemporaryFile", side_effect=lambda **kw: temporary(dir=self.root)), \
                patch("subprocess.check_output", side_effect=respond):
            status = "200"
            self.assertEqual(modules.github("org/test/releases/latest"), {"id": 42})
            status = "404"
            self.assertIsNone(modules.github("org/test/releases/latest"))
            status = "401"
            with self.assertRaisesRegex(ValueError, "HTTP 401"):
                modules.github("org/test/releases/latest")

    def test_release_command_scope(self):
        args = ["-P", "/tmp", "-O", "/tmp/example.deb.tmp", "--progress=dot", "-v"]
        url = "https://api.github.com/repos/org/test/releases/assets/42"
        command = _asset_command([*args, url])
        self.assertEqual(command[-1], url)
        self.assertNotIn("--location-trusted", command)
        self.assertNotIn("--retry-all-errors", command)
        self.assertEqual(command[command.index("--retry") + 1], "2")
        self.assertEqual(command[command.index("--retry-max-time") + 1], "120")
        self.assertNotIn("-v", command)
        for bad in (url.replace("https:", "http:"), url.replace("github.com", "example.org"),
                    url + "?test", url.replace("assets", "tags")):
            with self.assertRaises(ValueError):
                _asset_command([*args, bad])
