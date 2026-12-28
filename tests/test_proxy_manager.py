# SPDX-License-Identifier: GPL-3.0-or-later
"""Validate the pinned proxy-manager release and its product selection."""
from configparser import ConfigParser
from email.parser import Parser
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

from scripts.product import ROOT
from product_fixture import release_version, resolve


RECIPE = ROOT / "layers/meta-roboforge-modules/classes-recipe/roboforge-binary.bbclass"


class ProxyRelease(unittest.TestCase):
    def test_product_selection(self):
        for name in ("minimal", "full"):
            with self.subTest(product=name):
                _, overlay = resolve(ROOT / f"config/products/{name}.yml")
                header = overlay["local_conf_header"]["zz_rf_product"]
                packages = re.findall(r'^IMAGE_INSTALL:append = "([^"]*)"', header, re.M)
                items = " ".join(packages).split()
                self.assertEqual(items.count("proxy-manager"), 1)
                self.assertNotIn("roboforge-proxy-manager", items)

    def test_provider(self):
        source = RECIPE.read_text()
        self.assertIn("inherit roboforge-release", source)
        header = resolve(ROOT / "config/products/full.yml")[1]["local_conf_header"]["zz_rf_product"]
        self.assertIn('RF_BINARY_MODULES:append = " proxy-manager"', header)
        self.assertIn('RF_RELEASE_REPO:pn-proxy-manager = "horizon105457/proxy-manager"', header)
        self.assertNotIn("file://", source)

    @unittest.skipUnless(os.environ.get("RF_PROXY_DEB"), "set RF_PROXY_DEB to a trusted proxy deb")
    def test_release_payload(self):
        deb = Path(os.environ["RF_PROXY_DEB"])
        version = release_version("proxy-manager", deb)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["dpkg-deb", "-R", deb, root], check=True)
            control = Parser().parsestr((root / "DEBIAN/control").read_text())
            self.assertEqual(control["Package"], "proxy-manager")
            self.assertEqual(control["Version"], version)
            self.assertEqual(control["Architecture"], "all")
            self.assertIn("python3", control["Depends"])
            self.assertTrue(os.access(root / "usr/bin/proxy-manager", os.X_OK))
            for filename in ("etc/profile.d/proxy-manager.sh", "usr/share/rkrobot/proxy-shell.sh",
                             "usr/share/doc/proxy-manager/copyright"):
                self.assertTrue((root / filename).is_file(), filename)
            config = ConfigParser(interpolation=None)
            config.read(root / "etc/proxy-manager/proxy-manager.conf")
            self.assertEqual(config["proxy"]["targets"], "shell")
            self.assertIn(".local", config["proxy"]["no_proxy"].split(","))
            self.assertFalse((root / "etc/apt/apt.conf.d/90-rkrobot-proxy").exists())
            self.assertFalse((root / "etc/systemd/system/docker.service.d/90-rkrobot-proxy.conf").exists())
