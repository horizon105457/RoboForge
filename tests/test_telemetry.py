# SPDX-License-Identifier: GPL-3.0-or-later
"""Keep production telemetry independent of the source-build fixtures."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from product_fixture import release_version, resolve
from scripts.product import ROOT

RECIPE = ROOT / "layers/meta-roboforge-modules/classes-recipe/roboforge-binary.bbclass"


class TelemetryRelease(unittest.TestCase):
    def test_provider(self):
        source = RECIPE.read_text()
        self.assertIn("inherit roboforge-release", source)
        header = resolve(ROOT / "config/products/full.yml")[1]["local_conf_header"]["zz_rf_product"]
        self.assertIn('RF_BINARY_MODULES:append = " telemetry-agent"', header)
        self.assertIn('RF_RELEASE_REPO:pn-telemetry-agent = "horizon105457/telemetry-agent"', header)
        self.assertNotIn("file://", source)

    @unittest.skipUnless(os.environ.get("RF_TELEMETRY_DEB"), "set RF_TELEMETRY_DEB to a trusted release")
    def test_payload(self):
        deb = Path(os.environ["RF_TELEMETRY_DEB"])
        version = release_version("telemetry-agent", deb)
        for key, expected in (("Package", "telemetry-agent"), ("Version", version), ("Architecture", "all")):
            self.assertEqual(subprocess.check_output(["dpkg-deb", "-f", deb, key], text=True).strip(), expected)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["dpkg-deb", "-R", deb, root], check=True)
            self.assertFalse((root / "usr/bin/telemetry-receiver").exists())
            self.assertTrue((root / "usr/bin/telemetry-agent").is_file())
            self.assertIn("deb-systemd-helper", (root / "DEBIAN/postinst").read_text())
            lines = (root / "etc/telemetry-agent/telemetry-agent.conf").read_text().splitlines()
            self.assertIn("TELEMETRY_HUB_URL=", lines)
            self.assertIn("TELEMETRY_LOCAL_BIND_HOST=127.0.0.1", lines)
