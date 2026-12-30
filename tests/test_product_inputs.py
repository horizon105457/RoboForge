# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline contract checks. No site products, network or build cache required."""
from pathlib import Path
import tempfile
import unittest

import yaml

from product_fixture import fixture_modules
from scripts import modules as m, product as p

DEFAULT = p.ROOT / "config/default.yml"
PRODUCTS = p.ROOT / "config/products"
FIXTURES = p.ROOT / "tests/fixtures/recipes"


class ProductInputs(unittest.TestCase):
    def test_shared_products_and_fixtures(self):
        for path in [*PRODUCTS.glob("*.yml"), *FIXTURES.glob("*.yml")]:
            if path.name.startswith("local-") or path.name.endswith(".lock.yml"):
                continue
            with self.subTest(product=path.name):
                fixture_modules(path)
        minimal, _, _ = fixture_modules(PRODUCTS / "minimal.yml")
        self.assertEqual(set(minimal), {"proxy-manager", "nm-network-access"})
        _, pins, install = fixture_modules(FIXTURES / "cm5-minicore.yml")
        self.assertEqual(len(pins), 7)
        self.assertIn("camera-iq-ov13855", install)
        self.assertNotIn("camio", install)
        self.assertIn("rk-camio-full", install)
        self.assertNotIn("rk-camio", install)

    def test_channel_and_install_inheritance(self):
        data = p.read(DEFAULT)
        self.assertEqual(m.select(data), {})
        app = {"github": "example/sample-app", "enabled": True, "install": [],
               "deb": {"version": "1.0.0"},
               "source": {"build": "ros2", "branch": "main", "commit": "a" * 40,
                          "ros2": {"build_depends": ["ros-jazzy-rclcpp"]}}}
        data = p.merge(data, {"modules": {"sample-app": app}})
        self.assertEqual(m.installation(m.select(data), {}), [])
        override = {"install": None, "deb": {"version": None, "enabled": False},
                    "source": {"commit": None, "branch": "next"}}
        merged = p.merge(data, {"modules": {"sample-app": override}})
        selected = m.select(merged)
        self.assertEqual(m.installation(selected, {}), ["sample-app"])
        self.assertNotIn("deb", selected["sample-app"])
        self.assertIsNone(selected["sample-app"]["source"]["commit"])
        entry = {"source": {"github": app["github"], "branch": "next", "commit": "b" * 40}}
        m.validate(selected, {"sample-app": entry})
        lines = list(p.provider("sample-app", selected["sample-app"], entry))
        self.assertIn('RF_ROS2_MODULES:append = " sample-app"', lines)
        self.assertIn('RF_ROS2_UNDERLAY:append = " ros-jazzy-rclcpp"', lines)
        merged["modules"]["sample-app"]["source"]["enabled"] = False
        with self.assertRaises(ValueError):
            m.select(merged)

    def test_feature_and_schema(self):
        data = p.merge(p.read(DEFAULT), p.read(PRODUCTS / "minimal.yml"))
        data["system"]["network"]["wifi"] = False
        self.assertNotIn("nm-network-access", m.select(data))
        for name, bad in (("nm-network-access", {"enabled": True}),
                          ("camio", {"source": {"branch": "bad..ref"}}),
                          ("camio", {"source": {"private": True}}),
                          ("camio", {"enabled": "false"}), ("typo", {"enabled": True})):
            with self.subTest(module=name), self.assertRaises(ValueError):
                m.select(p.merge(data, {"modules": {name: bad}}))

    def test_machine_selection_before_fetch(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "target.yml"
            module = {"enabled": True, "machine": "rk3588"}
            data = {"board": "rk3576-soc", "build": {"target": "kernel"}, "modules": {"rkrobot-yolo": module}}
            for bad in ("rk3588", [], ["rk.*"], ["rk3576", False]):
                module["machine"] = bad
                path.write_text(yaml.safe_dump(data))
                with patch.object(m, "session", side_effect=AssertionError), patch(
                        "sys.argv", ["modules", str(path)]), self.assertRaises(ValueError):
                    m.main()
            module["machine"] = ["rk3588", "rk3576"]
            path.write_text(yaml.safe_dump(data))
            from product_fixture import resolve
            header = resolve(path)[1]["local_conf_header"]["zz_rf_product"]
            self.assertIn('COMPATIBLE_MACHINE:pn-rkrobot-yolo = "^(rk3588|rk3576)$"', header)
            data["features"] = {"gpu": {"enabled": True}}
            path.write_text(yaml.safe_dump(data))
            with self.assertRaisesRegex(ValueError, "unknown features"):
                p.configure(path)

    def test_exact_inputs(self):
        selected, pins, _ = fixture_modules(PRODUCTS / "full.yml")
        for bad in ({"camio": {"deb": {}}}, {"camio": {"source": {"branch": "other"}}},
                    {"camio": {"source": {"commit": "main"}}},
                    {"proxy-manager": {"deb": {"github": "other/project"}}},
                    {"proxy-manager": {"deb": {"architecture": "amd64"}}},
                    {"proxy-manager": {"deb": {"sha256": "bad"}}}, {"extra": {}}):
            with self.subTest(change=bad), self.assertRaises(ValueError):
                m.validate(selected, p.merge(pins, bad))
        for key, channel, override in (("camio", "source", {"commit": "a"*40}),
                                       ("proxy-manager", "deb", {"version": "9.9.9"})):
            with self.assertRaises(ValueError):
                m.validate(p.merge(selected, {key: {channel: override}}), pins)
        with self.assertRaises(ValueError):
            m.validate(selected, {})

    def test_public_provenance(self):
        header = 'RF_FEATURES = "ros2"\n'
        origin = p.provenance("test-builder", header)
        self.assertNotIn("bsp", p.provenance("test-builder", header, "kas/cm5.yml"))
        mini = p.provenance("test-builder", header, "kas/minicore.yml")
        pinned = p.load_yaml(p.ROOT / "kas/minicore.yml")["repos"]["minicore"]["commit"]
        self.assertEqual(mini["bsp"], {"minicore": pinned})
        self.assertEqual(origin, p.provenance("test-builder", header +
                         'RF_NETWORK_PROFILES = "/work/local/test"\nRF_PASSWORD_FILE = "secret.hash"'))
        self.assertNotEqual(origin["config_sha256"], p.provenance("test-builder", "")["config_sha256"])
        self.assertEqual(len(origin["isar"]), 40)

    def test_finish_reuses_job_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            child = Path(tmp) / "child.yml"
            overlay = Path(tmp) / "product.yml"
            child.write_text(yaml.safe_dump({"extends": [str(PRODUCTS / "minimal.yml")]}))
            from unittest.mock import patch
            with patch.object(m, "inputs", return_value=fixture_modules(child)[1]):
                with patch("sys.stderr") as warning:
                    base = p.render(child, overlay, builder="test-builder")
                self.assertIn("Public development credentials", str(warning.write.call_args_list))
            self.assertIn("test-builder", overlay.read_text())
            with patch.object(m, "inputs", side_effect=AssertionError):
                self.assertEqual(p.render(child, overlay, overlay), base)
            child.write_text(child.read_text() + "packages: [htop]\n")
            with self.assertRaisesRegex(ValueError, "changed"):
                p.render(child, overlay, overlay)

    def test_product_switch_rejected_before_fetch(self):
        import subprocess
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "build.sh").write_bytes((p.ROOT / "build.sh").read_bytes())
            product = root / "config/products/full.yml"
            product.parent.mkdir(parents=True)
            product.write_text("{}")
            marker = root / "build/.roboforge-workspace"
            marker.parent.mkdir()
            marker.write_text("build minimal proxy-manager\n")
            result = subprocess.run(["bash", root / "build.sh", "build", "full"],
                                    capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("before switching products", result.stderr)
            self.assertFalse((root / "cache/identity").exists())
            self.assertEqual(marker.read_text(), "build minimal proxy-manager\n")

    def test_launcher_excludes_second_job(self):
        import fcntl
        import os
        import subprocess
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "build.sh").write_bytes((p.ROOT / "build.sh").read_bytes())
            (root / "cache").mkdir()
            lock = os.open(root / "cache", os.O_RDONLY)
            try:
                fcntl.flock(lock, fcntl.LOCK_EX)
                result = subprocess.run(["bash", root / "build.sh", "init-local", "minimal", "fixture"],
                                        capture_output=True, text=True, timeout=5)
                self.assertIn("another build owns this workspace", result.stderr)
                self.assertEqual(result.returncode, 2)
            finally:
                os.close(lock)

    def test_pending_image_protected_before_resolution(self):
        import subprocess
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "build.sh").write_bytes((p.ROOT / "build.sh").read_bytes())
            product = root / "config/products/minimal.yml"
            product.parent.mkdir(parents=True)
            product.write_text("{}")
            image = root / "build/tmp/deploy/images/sample/example.wic"
            image.parent.mkdir(parents=True)
            image.write_text("fixture")
            image.with_suffix(".wic.bmap").write_text("fixture")
            result = subprocess.run(["bash", root / "build.sh", "build", "minimal", "proxy-manager"],
                                    capture_output=True, text=True)
            self.assertIn("unexported Wic", result.stderr)
            self.assertEqual(image.read_text(), "fixture")
