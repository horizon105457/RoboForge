# SPDX-License-Identifier: GPL-3.0-or-later
"""The product selects software, the board selects hardware."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import yaml

from product_fixture import offline_inputs
from scripts import boards, product
import verify_sdmmc as verify

ROOT = product.ROOT
BASE, MINI, YR = boards.PUBLIC.values()


class BoardSelection(unittest.TestCase):
    def test_equivalent_overrides(self):
        for label, product_name in ((BASE, "full"), (MINI, "full"), (YR, "minimal")):
            source = ROOT / "config/products" / (product_name + ".yml")
            pins = offline_inputs(product.configure(source, label)[0])
            expected = product.resolve(source, pins, board=label)
            self.assertIn(f'RF_PRODUCT_BOARD = "{label}"', expected[1]["local_conf_header"]["zz_rf_product"])
            for raw in (label.lower(), boards.board_key(label)):
                self.assertEqual(expected, product.resolve(source, pins, board=raw))
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "different.yml"
                path.write_text(yaml.safe_dump(dict(extends=[str(source)], board=label)))
                self.assertEqual(expected, product.resolve(path, pins))
                if label == MINI:
                    self.assertEqual(product.resolve(source, pins), product.resolve(path, pins, board=BASE))
                    self.assertIn("camera-iq-ov13855", str(expected))
                    self.assertNotIn("camera-iq-ov13855", str(product.resolve(source, pins)))

    def test_reject_before_fetch(self):
        for argv in (["--board"], ["--board", "../unknown"], ["--board", "unknown"],
                     ["--board", BASE, "--board", MINI], ["--board", YR]):
            result = subprocess.run([ROOT / "build.sh", "prepare", "full", *argv], capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"incompatible with yr7635-main-v20" if argv[-1] == YR else b"board", result.stderr)

    def test_recovery_matches_original_board(self):
        path = ROOT / "config/products/full.yml"
        pins = offline_inputs(product.configure(path)[0])
        with tempfile.TemporaryDirectory() as tmp, patch("scripts.modules.inputs", return_value=pins) as fetch:
            saved = Path(tmp) / "product.yml"
            product.render(path, saved, board=MINI)
            fetch.reset_mock()
            before = saved.read_bytes()
            with self.assertRaisesRegex(ValueError, "switching boards"):
                product.resolve(path, board=BASE, existing=saved)
            with self.assertRaisesRegex(ValueError, "product changed"):
                product.render(path, saved, previous=saved, board=BASE)
            product.render(path, saved, previous=saved, board=boards.board_key(MINI))
            self.assertEqual(before, saved.read_bytes())
            fetch.assert_not_called()

    def test_gpu_selection_and_legacy_metadata(self):
        mesa = {"libgl1-mesa-dri", "libegl-mesa0", "libgbm1"}
        firmware = {"rockchip-gpu-firmware"}
        config = "CONFIG_DRM_PANFROST=m"
        modules = b"kernel/drivers/gpu/drm/panfrost/panfrost.ko.zst:"
        with patch.object(verify, "inspect", return_value=b"Type: symlink") as inspect:
            for info in ({}, {"gpu_driver": None}):
                verify.check_gpu(None, mesa, info, verify.YR7635, "", b"")
            inspect.assert_not_called()
            for info in ({"gpu_stack": "panfrost"}, {"gpu_driver": "panfrost"}):
                verify.check_gpu(None, mesa, info, verify.YR7635, config, modules)
                inspect.assert_called_with(None, "stat /usr/lib/aarch64-linux-gnu/dri/panfrost_dri.so")
            for info, packages in (({"gpu_driver": "panthor"}, mesa),
                                   ({"gpu_driver": None}, mesa | firmware),
                                   ({"gpu_driver": "panfrost", "gpu_stack": "panthor"}, mesa)):
                with self.assertRaises(ValueError):
                    verify.check_gpu(None, packages, info, verify.YR7635, config, modules)

    def test_gpu_requires_matching_kernel_and_mesa(self):
        mesa = {"libgl1-mesa-dri", "libegl-mesa0", "libgbm1"}
        for machine, driver, other in ((verify.YR7635, "panfrost", "panthor"),
                                       (boards.board_key(BASE), "panthor", "panfrost")):
            packages = mesa | ({"rockchip-gpu-firmware"} if driver == "panthor" else set())
            config = f"CONFIG_DRM_{driver.upper()}=m"
            modules = f"kernel/drivers/gpu/drm/{driver}/{driver}.ko:".encode()
            info = {"gpu_driver": driver}
            for conflict in ("MALI_MIDGARD", "DRM_" + other.upper(), "MALI400"):
                with self.assertRaisesRegex(ValueError, "conflicting GPU"):
                    verify.check_gpu_kernel(config + f"\nCONFIG_{conflict}=y", driver, modules)
            with self.assertRaisesRegex(ValueError, "GPU driver mismatch"):
                wrong = boards.board_key(BASE) if machine == verify.YR7635 else verify.YR7635
                verify.check_gpu(None, packages, info, wrong, config, modules)
            with self.assertRaisesRegex(ValueError, "module index"):
                verify.check_gpu(None, packages, info, machine, config, b"")
            for missing in mesa:
                with self.assertRaisesRegex(ValueError, "Mesa packages"):
                    verify.check_gpu(None, packages - {missing}, info, machine, config, modules)
            with patch.object(verify, "inspect", return_value=b"") as inspect:
                with self.assertRaisesRegex(ValueError, "DRI entry"):
                    verify.check_gpu(None, packages, info, machine, config, modules)
                inspect.assert_called_once_with(None, f"stat /usr/lib/aarch64-linux-gnu/dri/{driver}_dri.so")

    def test_verification_uses_declared_contents(self):
        with patch.object(verify, "inspect", side_effect=lambda _, key: b"uninitialized" if key.endswith(
                "/etc/machine-id") else b""):
            for recipe in ("minimal", "full", "site"):
                info = dict(recipe=recipe, requested_packages=["sudo"])
                verify.check_product(None, {"sudo"}, info, "none", "rt")
                for invalid in (set(), {"sudo", "rkrobot-llm"}):
                    with self.assertRaises(ValueError):
                        verify.check_product(None, invalid, info, "none", "rt")
