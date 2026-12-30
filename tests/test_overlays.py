# SPDX-License-Identifier: GPL-3.0-or-later
import tempfile
import unittest
from pathlib import Path

from scripts.product import ROOT, merge, read
from product_fixture import resolve


class RecipeTest(unittest.TestCase):
    def test_runtime_overlay(self):
        fragment = read(ROOT / "config/overlays/robot-runtime.yml")
        self.assertEqual(set(fragment), {"features", "packages"})
        _, cfg = resolve(ROOT / "tests/fixtures/recipes/robot-runtime.yml")
        lines = cfg["local_conf_header"]["zz_rf_product"]
        self.assertIn('RF_UBOOT_POLICY = "unattended"', lines)
        for value in ('RF_FEATURES = "realtime ros2"', 'RF_FEATURE_ROS2_CONTROL_CONTROLLERS = "1"',
                      'RF_FEATURE_ROS2_DDS_DEFAULT = "cyclonedds"', 'IMAGE_PREINSTALL:append = " can-utils"'):
            self.assertIn(value, lines)
        for name in ("camio", "rkrobot-yolo", "rkrobot-llm", "docker.inc", "desktop.inc", "npu.inc"):
            self.assertNotIn(name, lines)

    def test_defaults_and_vision(self):
        base, cfg = resolve(ROOT / "tests/fixtures/recipes/cm5-robot.yml")
        self.assertEqual(base, "kas/cm5.yml")
        lines = cfg["local_conf_header"]["zz_rf_product"]
        self.assertIn('RF_UBOOT_POLICY = "unattended"', lines)
        self.assertIn('RF_SPLIT_BOOT = "1"', lines)
        self.assertNotIn("RF_HW_IMU", lines)
        self.assertIn('RF_FEATURES = "realtime opencv ros2 docker"', lines)
        self.assertIn('RF_FEATURE_OPENCV_DEVELOPMENT = "1"', lines)
        self.assertIn('RF_FEATURE_OPENCV_PYTHON = "1"', lines)
        packages = next(line for line in lines.splitlines() if line.startswith("IMAGE_PREINSTALL:append"))
        for item in ("build-essential cmake pkg-config python3-dev python3-numpy git curl rsync "
                     "htop can-utils v4l-utils python3-venv libdrm-dev libopengv-dev libiio-utils").split():
            self.assertIn(item, packages.split('"')[1].split())
        _, cfg = resolve(ROOT / "tests/fixtures/recipes/cm5-vision.yml")
        lines = cfg["local_conf_header"]["zz_rf_product"]
        self.assertIn('RF_FEATURES = "realtime multimedia gstreamer opencv ros2 docker"', lines)
        self.assertIn('RF_FEATURE_OPENCV_COMPONENTS = "core imgproc"', lines)
        self.assertIn('RF_KERNEL_PROFILE = "rt"', lines)

    def test_camera_layers_are_opt_in(self):
        robot = ROOT / "tests/fixtures/recipes/cm5-robot.yml"
        _, default = resolve(robot)
        self.assertNotIn("camera", str(default))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "camera.yml"
            for overlay, package, ros in (("rk-camio", "rk-camio", False),
                                          ("scam-ros2", "rkrobot-usb-camera-ros", True)):
                fragment = ROOT / f"config/overlays/{overlay}.yml"
                path.write_text(f"extends: ['{robot}', '{fragment}']\n")
                if ros:
                    with self.assertRaisesRegex(ValueError, "scam-ros2"):
                        resolve(path)
                    with path.open("a") as f:
                        f.write("modules:\n  scam-ros2:\n    github: example/scam-ros2\n    source: {branch: main, build: recipe, commit: '" + "1"*40 + "'}\n")
                _, cfg = resolve(path)
                layers = cfg["repos"]["roboforge"]["layers"]
                self.assertIn("layers/meta-roboforge-camera", layers)
                self.assertIn("layers/meta-roboforge-ros", layers)
                lines = cfg["local_conf_header"]["zz_rf_product"].splitlines()
                self.assertIn(f'IMAGE_INSTALL:append = " {package}"', lines)
                self.assertEqual('RF_FEATURE_GSTREAMER_HARDWARE = "1"' in lines, ros)

    def test_opencv_is_a_product_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "minimal.yml"
            robot = ROOT / "tests/fixtures/recipes/cm5-robot.yml"
            path.write_text(f"extends: ['{robot}']\nfeatures: {{opencv: {{enabled: false}}}}\n"
                            "packages: []\n")
            _, cfg = resolve(path)
            lines = cfg["local_conf_header"]["zz_rf_product"]
            self.assertIn('RF_FEATURES = "realtime ros2 docker"', lines)
            self.assertNotIn("require conf/features/opencv.inc", lines)
            self.assertNotIn("build-essential", lines)

    def test_lists_replace_and_maps_merge(self):
        self.assertEqual(merge({"a": {"b": ["a", "b"], "c": True}}, {"a": {"b": []}}),
                         {"a": {"b": [], "c": True}})

    def test_cycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cycle.yml"
            path.write_text("extends: [cycle.yml]\n")
            with self.assertRaisesRegex(ValueError, "cyclic"):
                read(path)

    def test_platform_precedes_framework_regardless_of_yaml_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ordered.yml"
            path.write_text("board: orangepi-cm5-base\nfeatures:\n"
                            "  opencv: {enabled: true}\n"
                            "  gstreamer: {enabled: true, hardware: false}\n"
                            "  multimedia: {enabled: true, processing: false}\n")
            _, cfg = resolve(path)
            lines = cfg["local_conf_header"]["zz_rf_product"]
            self.assertIn('RF_FEATURES = "multimedia gstreamer opencv"', lines)
            self.assertIn('RF_FEATURE_MULTIMEDIA_PROCESSING = "0"', lines)
            self.assertIn('RF_FEATURE_GSTREAMER_HARDWARE = "0"', lines)
            self.assertIn('RF_FEATURE_MULTIMEDIA_CODEC = "1"', lines)

    def test_native_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "kernel.yml"
            path.write_text("board: orangepi-cm5-base\nbuild: {target: kernel}\n")
            _, cfg = resolve(path)
            self.assertEqual(cfg["target"], "linux-rockchip")
            self.assertNotIn("RF_SPLIT_BOOT", cfg["local_conf_header"]["zz_rf_product"])

    def test_unsupported_options_fail(self):
        for delta in ("features: {missing: {enabled: true}}",
                      "features: {opencv: {enabled: 1}}",
                      "features: {gstreamer: {enabled: true, hardware: invalid}}",
                      "hardware: {imuu: true}", "kernel: {series: '6.18'}",
                      "packages: ['--force-yes']", "build: {jobs: -1}"):
            with self.subTest(delta=delta), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "invalid.yml"
                path.write_text("board: orangepi-cm5-base\n" + delta + "\n")
                with self.assertRaises(ValueError):
                    resolve(path)
