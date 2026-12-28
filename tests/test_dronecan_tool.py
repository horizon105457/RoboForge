# SPDX-License-Identifier: GPL-3.0-or-later
"""Check the published CLI and its image integration without a CAN interface."""
from email.parser import Parser
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

from scripts.product import ROOT
from product_fixture import release_version, resolve


SUPPORT = ROOT / "layers/meta-roboforge-products/recipes-support"
RECIPE = ROOT / "layers/meta-roboforge-modules/classes-recipe/roboforge-binary.bbclass"


class DroneCANRelease(unittest.TestCase):
    def test_selection(self):
        for product in ("minimal", "full"):
            config = resolve(ROOT / f"config/products/{product}.yml")[1]
            data = config["local_conf_header"]["zz_rf_product"]
            packages = " ".join(re.findall(r'^IMAGE_INSTALL:append = "([^"]*)"', data, re.M)).split()
            for name in ("dronecan-tool", "python3-dronecan"):
                self.assertEqual(packages.count(name), int(product == "full"))
            self.assertNotIn("esc-tool", packages)

    def test_provider(self):
        source = RECIPE.read_text()
        self.assertIn("inherit roboforge-release", source)
        header = resolve(ROOT / "config/products/full.yml")[1]["local_conf_header"]["zz_rf_product"]
        self.assertIn('RF_BINARY_MODULES:append = " dronecan-tool"', header)
        self.assertIn('RF_RELEASE_REPO:pn-dronecan-tool = "horizon105457/dronecan-tool"', header)
        self.assertNotIn("file://", source)
        self.assertTrue(any((SUPPORT / "python3-dronecan").glob("python3-dronecan_*.bb")))

    @unittest.skipUnless(os.getenv("RF_DRONECAN_TOOL_DEB"), "set RF_DRONECAN_TOOL_DEB to a trusted release")
    def test_release(self):
        deb = Path(os.environ["RF_DRONECAN_TOOL_DEB"])
        version = release_version("dronecan-tool", deb)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["dpkg-deb", "-R", deb, root], check=True)
            meta = Parser().parsestr((root / "DEBIAN/control").read_text())
            self.assertEqual((meta["Package"], meta["Version"], meta["Architecture"]),
                             ("dronecan-tool", version, "all"))
            deps = {entry.split()[0] for entry in meta["Depends"].split(",")}
            self.assertTrue({"python3-dronecan", "python3-intelhex", "python3-yaml"} <= deps)
            self.assertTrue(os.access(root / "usr/bin/dronecan-tool", os.X_OK))
            self.assertFalse(any(root.rglob("*.service")))
            self.assertFalse((root / "DEBIAN/postinst").exists())
