# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path
import tempfile
import unittest

from scripts.product import ROOT
from product_fixture import resolve


class RecipeTests(unittest.TestCase):
    def test_development(self):
        base, output = resolve(ROOT / "tests/fixtures/recipes/development.yml")
        self.assertEqual(base, "kas/noble.yml")
        self.assertEqual(output["target"], "roboforge-rootfs")
        conf = output["local_conf_header"]["zz_rf_product"]
        self.assertIn('IMAGE_FSTYPES = "tar"', conf)
        self.assertIn('RF_FEATURES = "opencv ros2"', conf)
        self.assertNotIn("RF_KERNEL_", conf)
        self.assertNotIn("RF_ROOT_PARTUUID", conf)
        self.assertNotIn("RF_AUTHORIZED_KEYS", conf)
        self.assertIn("layers/meta-roboforge-ros", output["repos"]["roboforge"]["layers"])

    def test_local_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            template = ROOT / "tests/fixtures/recipes/development.yml"
            (root / "parent.yml").write_text(f"extends: ['{template}']\nfeatures: {{ros2: {{enabled: false}}}}\n")
            path = root / "child.yml"
            path.write_text("extends: [parent.yml]\nsystem: {hostname: lab-02}\npackages: [git]\n")
            _, output = resolve(path)
            conf = output["local_conf_header"]["zz_rf_product"]
            self.assertIn('RF_FEATURES = "opencv"', conf)
            self.assertIn('RF_HOSTNAME = "lab-02"', conf)
            self.assertNotIn("build-essential", conf)
            self.assertNotIn("repos", output)

    def test_userspace_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.yml"
            for extra in ('kernel: {series: "6.12"}', 'build: {target: image}', 'extends: [test.yml]'):
                path.write_text(f"board: arm64\n{extra}\n")
                with self.assertRaises(ValueError):
                    resolve(path)
