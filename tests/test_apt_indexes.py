# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the image's APT policy offline with the registered sources."""
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest

from scripts.product import ROOT
from product_fixture import resolve


PRODUCTS = ROOT / "layers/meta-roboforge-products"
ROS = ROOT / "layers/meta-roboforge-ros"


class AptIndexes(unittest.TestCase):
    def test_product_policy(self):
        def config(path):
            return resolve(path)[1]["local_conf_header"]["zz_rf_product"]

        full = ROOT / "config/products/full.yml"
        feature = "require conf/features/apt.inc"
        self.assertIn(feature, config(full))
        self.assertNotIn(feature, config(full.with_name("minimal.yml")))
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp) / "site.yml"
            site.write_text(f"extends: [{full}]\nfeatures: {{apt: {{mode: empty}}}}\n")
            self.assertNotIn(feature, config(site))

    def test_binary_targets(self):
        task = (PRODUCTS / "classes-recipe/roboforge-apt-indexes.bbclass").read_text()
        self.assertIn("addtask rf_apt_indexes after do_rootfs_install before do_rootfs_finalize", task)
        flags = task.split("/usr/bin/apt-get update", 1)[1].split("\nEOF", 1)[0]
        options = shlex.split(flags.replace("\\\n", " "))
        self.assertIn("Acquire::GzipIndexes=true", options)
        self.assertIn("APT::Update::Error-Mode=any", options)
        with tempfile.TemporaryDirectory() as tmp:
            sources = Path(tmp) / "test.list"
            sources.write_text((PRODUCTS / "conf/distro/noble-universe-arm64.list").read_text()
                               + (ROS / "conf/distro/ros2-noble.list").read_text())
            uris = subprocess.check_output([
                "apt-get", "--print-uris", "-o", "APT::Architecture=arm64",
                "-o", f"Dir::Etc::SourceList={sources}", "-o", "Dir::Etc::SourceParts=-",
                "-o", f"Dir::State::lists={tmp}/lists", *options, "update"], text=True)
        for suite in ("noble", "noble-updates", "noble-security"):
            for component in ("main", "universe"):
                self.assertIn(f"/dists/{suite}/{component}/binary-arm64/Packages", uris)
        self.assertIn("/ros2/ubuntu/dists/noble/main/binary-arm64/Packages", uris)
        for excluded in ("/source/Sources", "/i18n/", "isar-apt"):
            self.assertNotIn(excluded, uris)
