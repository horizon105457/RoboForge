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
            for conflict in ("MALI_MIDGARD", "MALI_BIFROST", "DRM_" + other.upper(), "MALI400"):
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

    def test_camio_media_access(self):
        rules = b"""# access for video
SUBSYSTEM=="mpp_class", KERNEL=="mpp_service", GROUP="video", MODE="0660"
SUBSYSTEM=="misc", KERNEL=="rga", GROUP="video", MODE="0660"
SUBSYSTEM=="dma_heap", KERNEL=="system", GROUP="video", MODE="0660"
SUBSYSTEM=="dma_heap", KERNEL=="system-uncached", GROUP="video", MODE="0660"
"""
        with patch.object(verify, "inspect", return_value=rules) as read:
            verify.check_media_access(None)
            for bad in (b"", rules.replace(b"0660", b"0666"), rules.replace(b"video", b"root"),
                        rules.replace(b"system-uncached", b"*"), b"\n".join(rules.splitlines()[:-1])):
                read.return_value = bad
                with self.assertRaisesRegex(ValueError, "media permissions"):
                    verify.check_media_access(None)

    def test_camio_full_requires_matching_provider(self):
        common = {"rk-camio", "rk-camio-preview", "rk-camio-rga", "rkrobot-scam-source",
                  "gstreamer1.0-rkrobot-unixfd", "librkrobot-camera-api3", "gstreamer1.0-plugins-bad"}
        for machine, csi, runtime, wrong in (
                (boards.board_key(BASE), "rk-camio-csi-isp30", "rockchip-rkaiq-runtime", "rk-camio-csi-isp39"),
                (verify.YR7635, "rk-camio-csi-isp39", "rockchip-rkaiq-isp39-runtime", "rk-camio-csi-isp30")):
            packages = dict.fromkeys(common, "0.6.8")
            packages.update({csi: "0.1+r2", "rk-camio-full": "0.1+r2", runtime: "6.33.0+rfr1"})
            if machine == verify.YR7635:
                kernel = "linux-image-6.12.69-rf-rk3576-rt"
                with self.assertRaisesRegex(ValueError, "RGA kernel"):
                    verify.check_camio_full(packages | {kernel: "6.12.69+rfr9"}, machine)
                packages[kernel] = "6.12.69+rfr11"
            verify.check_camio_full(packages, machine)
            if machine == verify.YR7635:
                with self.assertRaisesRegex(ValueError, "automatic core"):
                    verify.check_camio_full(packages | {"rk-camio-rga": "0.6.7"}, machine)
            for missing in common | {csi, runtime}:
                with self.assertRaises(ValueError):
                    verify.check_camio_full({k: v for k, v in packages.items() if k != missing}, machine)
            for conflict in ({csi: "0.1+r1"}, {runtime: "6.32.0"}, {wrong: "0.1+r2"}):
                with self.assertRaises(ValueError):
                    verify.check_camio_full(packages | conflict, machine)

    def test_rga_needs_installed_kernel_provider(self):
        status = "Status: install ok installed\nVersion: 1\n"
        plugin = "Package: rk-camio-rga\n" + status
        meta = "linux-rf-board-6.12-rt"
        kernel = f"Package: {meta}\n" + status + "Provides: roboforge-board-boot, rockchip-rga-abi (= 1.3.13)"
        self.assertIn("rk-camio-rga", verify.installed_packages(plugin + "\n" + kernel, meta))
        for bad in ("", kernel.replace("1.3.13", "1.3.12"), kernel.replace("board-", "other-"),
                    kernel.replace("install ok installed", "deinstall ok config-files")):
            with self.assertRaisesRegex(ValueError, "RGA ABI"):
                verify.installed_packages(plugin + "\n" + bad, meta)

    def test_verification_uses_declared_contents(self):
        with patch.object(verify, "inspect", side_effect=lambda _, key: b"uninitialized" if key.endswith(
                "/etc/machine-id") else b""):
            for recipe in ("minimal", "full", "site"):
                info = dict(recipe=recipe, requested_packages=["sudo"])
                verify.check_product(None, {"sudo"}, info, "none", "rt")
                for invalid in (set(), {"sudo", "rkrobot-llm"}):
                    with self.assertRaises(ValueError):
                        verify.check_product(None, invalid, info, "none", "rt")
