# SPDX-License-Identifier: GPL-3.0-or-later
"""Site-only module files must reach the image and stay out of metadata."""
import hashlib
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import yaml

from scripts.product import ROOT
from product_fixture import resolve
import verify_sdmmc as verify


IMAGE = ROOT / "layers/meta-roboforge-products/recipes-core/images"


class SiteConfigs(unittest.TestCase):
    def header(self, modules):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "site.yml"
            path.write_text(yaml.safe_dump({
                "extends": [str(ROOT / "config/products/full.yml")], "modules": modules,
            }))
            return resolve(path)[1]["local_conf_header"]["zz_rf_product"]

    def test_optional_overrides(self):
        for name, var in (("telemetry-agent", "RF_TELEMETRY_CONFIG"), ("proxy-manager", "RF_PROXY_CONFIG")):
            self.assertNotIn(var, self.header({}))
            self.assertNotIn(var, self.header({name: {"enabled": False}}))
            self.assertNotIn(var, self.header({name: {"config_file": None}}))
            header = self.header({name: {"config_file": "local/example/site.conf"}})
            self.assertIn(f'{var} = "/work/local/example/site.conf"', header)
            self.assertIn(name, header.split("IMAGE_INSTALL:append")[-1])
            for invalid in ("local/../outside.conf", "/tmp/x.conf", "local/x.yaml", False):
                with self.assertRaises(ValueError):
                    self.header({name: {"config_file": invalid}})
        with self.assertRaises(ValueError):
            self.header({"camio": {"config_file": "local/site.conf"}})

    def test_install_and_time_policy(self):
        code = (IMAGE / "session.inc").read_text()
        for name, var, mode in (("telemetry-agent", "RF_TELEMETRY_CONFIG", "600"),
                                ("proxy-manager", "RF_PROXY_CONFIG", "644")):
            self.assertRegex(code, rf"(?m)^RF_SITE_FILES:append = .*{var}")
            self.assertIn(f"install -Dm{mode} -o root -g root '${{{var}}}'", code)
            self.assertIn(f"/etc/{name}/{name}.conf", code)
        self.assertIn("/usr/bin/proxy-manager config check", code)
        config = (IMAGE / "files/configure-system").read_text()
        self.assertIn("PollIntervalMaxSec=256", config)
        self.assertIn("enable systemd-timesyncd.service", config)
        subprocess.run(["sh", "-n", IMAGE / "files/configure-system"], check=True)

    def test_telemetry_requires_one_destination(self):
        code = (IMAGE / "session.inc").read_text()
        program = code.split("awk '/^TELEMETRY_HUB_URL=", 1)[1].split("'", 1)[0]
        valid = "TELEMETRY_HUB_URL=http://station.local:9100/telemetry\n"
        for body, ok in ((valid, True), ("TELEMETRY_HUB_URL=\n", False), (valid * 2, False),
                         ("TELEMETRY_HUB_URL=http:///path", False), ("", False)):
            result = subprocess.run(["awk", "/^TELEMETRY_HUB_URL=" + program], input=body, text=True)
            self.assertEqual(result.returncode, 0 if ok else 1)

    def test_inference_override_only_changes_selected_app(self):
        layer = ROOT / "layers/meta-roboforge-inference/recipes-inference/images"
        code = (layer / "roboforge-rootfs.bbappend").read_text()
        self.assertIn('d.appendVar("RF_SITE_FILES", " " + path)', code)
        install = code[code.index("rf_inference_configs()"):]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("rkrobot-yolo", "rkrobot-llm"):
                dest = root / "etc" / name / "config.yaml"
                dest.parent.mkdir(parents=True)
                dest.write_bytes(b"default\n")
            site = root / "site.yaml"
            site.write_bytes(b"input: {frame_stride: 2, view: left}\n")
            script = 'set -eu\nrun_privileged() { "$@"; }\n' + install + '\nrf_inference_configs\n'
            subprocess.run(["sh", "-c", script], check=True, env={
                "ROOTFSDIR": tmp, "RF_INFERENCE_CONFIGS": f"rkrobot-yolo={site}"})
            target = root / "etc/rkrobot-yolo/config.yaml"
            self.assertEqual(target.read_bytes(), site.read_bytes())
            self.assertEqual(target.stat().st_mode & 0o777, 0o644)
            self.assertEqual((root / "etc/rkrobot-llm/config.yaml").read_bytes(), b"default\n")

    def test_verify_inference_config(self):
        name = "rkrobot-yolo"
        data = b"input: {frame_stride: 2, view: left}\n"
        config = {name: hashlib.sha256(data).hexdigest()}
        attrs = b"Type: regular Mode: 0644 User: 0 Group: 0"
        with patch.object(verify, "inspect", side_effect=[attrs, data]) as inspect:
            verify.check_module_configs(None, {name}, config, [name])
            inspect.assert_called_with(None, "cat /etc/rkrobot-yolo/config.yaml")
        with patch.object(verify, "inspect", side_effect=[attrs, data.replace(b"2", b"1")]):
            with self.assertRaises(ValueError):
                verify.check_module_configs(None, {name}, config, [name])

    def test_verify_rejects_missing_changed_or_world_readable_telemetry(self):
        name = "telemetry-agent"
        data = b"TELEMETRY_HUB_URL=http://station.local:9100/telemetry\n"
        config = {name: hashlib.sha256(data).hexdigest()}
        attrs = b"Type: regular Mode: 0600 User: 0 Group: 0"
        with self.assertRaises(ValueError):
            verify.check_module_configs(None, {name}, {}, [name])
        with patch.object(verify, "inspect", side_effect=[attrs, data]):
            verify.check_module_configs(None, {name}, config, [name])
        for reply in ([attrs, b"changed"], [attrs.replace(b"0600", b"0644")]):
            with patch.object(verify, "inspect", side_effect=reply), self.assertRaises(ValueError):
                verify.check_module_configs(None, {name}, config, [])
