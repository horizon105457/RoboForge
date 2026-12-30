# SPDX-License-Identifier: GPL-3.0-or-later
"""Host selection, failure isolation and shared cache regression checks."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, call, patch

from product_fixture import fixture_modules, resolve
from scripts import modules as r, product


class ImportedPackages(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("RF_RELEASE_DEBS"), "requires an Isar release build")
    def test_imported_packages(self):
        deploy = Path(os.environ["RF_RELEASE_DEBS"]).resolve()
        pins = product.module_inputs(product.load_yaml(deploy.parents[3] / "product.yml"))
        self.check_imports(deploy, pins)

    def test_incomplete_import_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            deploy = Path(tmp)
            _, pins, _ = fixture_modules(Path("config/products/minimal.yml"))
            name = "nm-network-access"
            folder = deploy / name
            folder.mkdir()
            (folder / r.filename(name, pins[name]["deb"])).touch()
            with patch.object(r, "verify"), self.assertRaisesRegex(AssertionError, "proxy-manager"):
                self.check_imports(deploy, pins)

    def check_imports(self, deploy, pins):
        checked = []
        for name, entry in pins.items():
            folder = deploy / name
            if "deb" not in entry:
                continue
            pin = entry["deb"]
            self.assertTrue(folder.is_dir(), f"missing release directory: {name}")
            with self.subTest(module=name):
                asset = r.filename(name, pin)
                self.assertEqual({p.name for p in folder.glob("*.deb")}, {asset})
                r.verify(folder / asset, name, pin)
                checked.append(name)
        self.assertTrue(checked, "no imported module packages found")


class Releases(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "site.yml"
        self.sources, self.pins, _ = fixture_modules(Path("config/products/full.yml"))
        self.name = "dronecan-tool"
        self.pin = self.pins[self.name]["deb"]
        self.sources[self.name]["deb"] = {}  # Exercise floating versions on a local override.

    def test_shared_inputs_are_pinned(self):
        for profile in ("minimal", "full"):
            selected, pins, _ = fixture_modules(Path(f"config/products/{profile}.yml"))
            for name, spec in selected.items():
                with self.subTest(profile=profile, module=name):
                    self.assertEqual(len({"deb", "source"} & spec.keys()), 1)
                    self.assertFalse(spec.get("private"))
                    if "deb" in spec:
                        self.assertTrue(spec["deb"]["version"])
                        self.assertRegex(spec["deb"]["sha256"], "^[0-9a-f]{64}$")
                    else:
                        self.assertRegex(spec["source"]["commit"], "^[0-9a-f]{40}$")

    def test_anonymous_shared_sessions(self):
        for profile in ("minimal", "full"):
            with self.subTest(profile=profile):
                selected, pins, _ = fixture_modules(Path(f"config/products/{profile}.yml"))
                with patch.object(r.subprocess, "check_output", return_value=json.dumps(pins)) as invoke:
                    self.assertEqual(r.session(selected, "remote"), pins)
                    self.assertEqual(invoke.call_args.args[0][-1], "public")

    def test_pinned_release_cannot_fall_back_or_change(self):
        selected, pins, _ = fixture_modules(Path("config/products/minimal.yml"))
        name = "proxy-manager"
        spec = selected[name]
        fetcher = Mock()
        with patch.object(r, "release", return_value=None), self.assertRaisesRegex(ValueError, "no suitable"):
            r.choose(name, spec, "remote", fetcher)
        fetcher.fetch_git.assert_not_called()
        pin = dict(pins[name]["deb"], sha256="0"*64)
        with patch.object(r, "release", return_value=(pin, "asset")), self.assertRaisesRegex(ValueError, "SHA-256"):
            r.choose(name, spec, "remote", fetcher)
        fetcher.fetch_deb.assert_not_called()

    def test_release_install_identity(self):
        self.sources[self.name]["install"] = ["telemetry-agent"]
        with self.assertRaisesRegex(ValueError, "own package"):
            r.validate(self.sources, self.pins)
        self.sources[self.name]["install"] = []
        r.validate(self.sources, self.pins)

    def test_duplicate_key_rejected(self):
        self.path.write_text("modules: {}\nmodules: {}\n")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            product.load_yaml(self.path)

    def test_provider_selection(self):
        with patch.object(r, "session", side_effect=AssertionError):
            header = resolve(Path("config/products/full.yml"))[1]["local_conf_header"]["zz_rf_product"]
        for name, entry in self.pins.items():
            if "deb" in entry:
                self.assertIn(f'RF_RELEASE_SHA256:pn-{name} = "{entry["deb"]["sha256"]}"', header)
            else:
                self.assertIn(f'RF_GIT_REV_{name} = "{entry["source"]["commit"]}"', header)

    def test_release_lookup(self):
        name = self.name
        data = dict(tag_name="v1.2.3", draft=False, prerelease=False, assets=[
            dict(id=42, state="uploaded", digest="sha256:"+"a"*64, name=f"{name}_1.2.3_{arch}.deb")
            for arch in ("amd64", "all", "arm64")])
        with patch.object(r, "github", return_value=data):
            pin, url = r.release(name, self.sources[name])
            self.assertEqual(pin["architecture"], "arm64")
            self.assertEqual(url, f"https://api.github.com/repos/{pin['github']}/releases/assets/42")
            data["assets"][-1]["digest"] = ""
            with self.assertRaises(ValueError):
                r.release(name, self.sources[name])

    def test_fallback_requires_confirmed_absence(self):
        spec = dict(self.sources[self.name], source={"branch": "main"})
        fetcher = Mock()
        with patch.object(r, "github", side_effect=[None, None]), self.assertRaises(ValueError):
            r.choose(self.name, spec, "remote", fetcher)
        fetcher.fetch_git.assert_not_called()
        fetcher.fetch_git.return_value = "1"*40
        with patch.object(r, "github", side_effect=[None, []]):
            self.assertIn("source", r.choose(self.name, spec, "remote", fetcher))

    def test_cache_is_verified(self):
        dest = self.path.parent / r.filename(self.name, self.pin)
        dest.write_bytes(b"invalid")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            r.verify(dest, self.name, self.pin)
        with patch.object(r.subprocess, "check_output", return_value="wrong 1.0.0 all"):
            with self.assertRaisesRegex(ValueError, "metadata"):
                r.verify(dest, self.name, dict(self.pin, sha256=hashlib.sha256(dest.read_bytes()).hexdigest()))

    def test_local_selection_and_integrity(self):
        name = self.name
        spec = self.sources[name].copy()
        spec.pop("source", None)
        fetcher = Mock(downloads=self.path.parent, verify_deb=r.verify)
        with patch.object(r, "github", side_effect=AssertionError), patch.object(r.subprocess, "check_output") as dpkg:
            self.assertIsNone(r.choose(name, spec, "local", fetcher))
            for version in ("1.0.9", "1.0.10"):
                pin = dict(self.pin, version=version, sha256=hashlib.sha256(b"asset").hexdigest())
                dest = fetcher.downloads / r.filename(name, pin)
                dest.write_bytes(b"asset")
                dest.with_suffix(".deb.json").write_text(json.dumps(pin))
            dpkg.return_value = f"{name} 1.0.10 all"
            self.assertEqual(r.choose(name, spec, "local", fetcher), {"deb": pin})
            self.assertIsNone(r.choose(name, dict(spec, github="another/repo"), "local", fetcher))
            dpkg.return_value = f"{name} 1.0.9 all"
            self.assertEqual(r.choose(name, dict(spec, deb={"version": "1.0.9"}), "local", fetcher)["deb"]["version"], "1.0.9")
            dest.write_bytes(b"broken")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                r.choose(name, dict(spec, source={"branch": "main"}), "local", fetcher)
            fetcher.local_git.assert_not_called()

    def test_offline_source_and_preview(self):
        spec = dict(self.sources[self.name], source={"branch": "main"})
        fetcher = Mock(downloads=self.path.parent)
        fetcher.local_git.return_value = "a"*40
        with patch.object(r, "release", return_value=(self.pin, "asset")) as api:
            self.assertIn("source", r.choose(self.name, spec, "local", fetcher))
            api.assert_not_called()
            self.assertEqual(r.choose(self.name, spec, "check", fetcher), {"deb": self.pin})
            fetcher.fetch_deb.assert_not_called()

    def test_disabled_network_cannot_be_requested_indirectly(self):
        data = r.requirements(Path("config/products/minimal.yml"))
        data["system"]["network"]["wifi"] = False
        data["modules"]["proxy-manager"]["install"] = ["nm-network-access"]
        with self.assertRaises(ValueError):
            r.select(data)

    def test_only_missing_inputs_reach_remote(self):
        selected = {k: self.sources[k] for k in (self.name, "camio")}
        local = {"camio": self.pins["camio"]}
        remote = {self.name: {"deb": self.pin}}
        with patch.object(r, "session", side_effect=[local, remote]) as session:
            self.assertEqual(r.inputs(selected, "prepare"), dict(local, **remote))
            self.assertEqual(session.call_args_list, [call(selected, "local"),
                                                      call({self.name: selected[self.name]}, "remote")])
        with patch.object(r, "session", return_value=local) as session:
            with self.assertRaisesRegex(ValueError, "prepare"):
                r.inputs(selected)
            session.assert_called_once_with(selected, "local")
        with patch.object(r, "session", side_effect=ValueError("corrupt")) as session:
            with self.assertRaisesRegex(ValueError, "corrupt"):
                r.inputs(selected, "prepare")
            session.assert_called_once()

    def test_refresh_reports_next_local_choice(self):
        spec = dict(self.sources[self.name], source={"branch": "main"})
        upstream = {self.name: {"source": dict(github=spec["github"], branch="main", commit="b"*40)}}
        with patch("sys.argv", ["prepare", "config/products/full.yml", "--refresh", self.name]), \
                patch.object(r, "select", return_value={self.name: spec}), \
                patch.object(r, "session", side_effect=[upstream, {self.name: {"deb": self.pin}}]), \
                patch("builtins.print") as output:
            r.main()
            output.assert_any_call(self.name, "refreshed", "source", "b"*40)
            output.assert_any_call(self.name, "selected", "deb", self.pin["version"])

    def test_invalid_product_never_fetches(self):
        self.path.write_text(f"extends: [{product.ROOT}/config/products/full.yml]\npackages: ['bad package']\n")
        with patch.object(r, "session", side_effect=AssertionError), self.assertRaises(ValueError):
            product.resolve(self.path, action="prepare")

    def test_fixed_source_preview_is_local(self):
        sha = "f" * 40
        self.path.write_text("board: orangepi-cm5-base\nmodules:\n  camio:\n    enabled: true\n    source:\n"
                             f"      commit: {sha}\n")
        with patch("sys.argv", ["prepare", str(self.path), "--refresh", "camio", "--check"]), \
                patch.object(r, "session", side_effect=AssertionError), patch("builtins.print") as output:
            r.main()
            output.assert_called_once_with("camio", "declared (unverified)", "source", sha)

    def test_native_session_contract(self):
        with patch.object(r.subprocess, "check_output") as invoke:
            self.assertEqual(r.inputs({}), {})
            invoke.assert_not_called()
            invoke.return_value = json.dumps(self.pins)
            self.assertEqual(r.inputs(self.sources, "prepare"), self.pins)
            invoke.assert_called_once()
            request = json.loads(invoke.call_args.kwargs["input"])
            self.assertEqual(request, {"mode": "local", "modules": self.sources})
            invoke.return_value = '{"other": {}}'
            with self.assertRaisesRegex(ValueError, "unexpected"):
                r.inputs(self.sources)

    def test_incomplete_remote_selection_is_fatal(self):
        with patch.object(r.subprocess, "check_output", return_value="{}"):
            with self.assertRaisesRegex(ValueError, "cover exactly"):
                r.inputs(self.sources, "prepare")
