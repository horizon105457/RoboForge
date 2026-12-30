# SPDX-License-Identifier: GPL-3.0-or-later
"""Product selection, on-link startup and offline verification."""
import hashlib
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import yaml

from scripts.product import ROOT
from product_fixture import resolve
import verify_sdmmc as verify


station = runpy.run_path(str(ROOT / "layers/meta-roboforge-products/recipes-core/images/files/configure-station"))
DEVICE = "/dev/v4l/by-path/fixture"
ADDRESS = "10.88.0.1"
CAMERA = yaml.safe_dump({"config_version": 3, "vio": {
    "enabled": True, "calibration": station["RIG"],
    "source": {"factory": "rkrobotscamsrc",
               "properties": f"device={DEVICE} width=4000 height=1200 fps-n=30 fps-d=1"},
    "stream": {"enabled": True, "bind_address": ADDRESS},
}}).encode()
RIG = yaml.safe_dump({"instance": "vio", "device": DEVICE, "output": [3840, 1200, 30, 1]}).encode()


class Station(unittest.TestCase):
    def header(self, **extra):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "site.yml"
            path.write_text(yaml.safe_dump({"extends": [str(ROOT / "config/products/full.yml")], **extra}))
            return resolve(path)[1]["local_conf_header"]["zz_rf_product"]

    def test_shared_and_private(self):
        shared = self.header()
        self.assertIn('RF_FEATURE_ROS2_DISCOVERY = "localhost"', shared)
        self.assertIn('RF_FEATURE_ROS2_FOXGLOVE = "1"', shared)
        self.assertIn('RF_FEATURE_ROS2_FOXGLOVE_BIND = "disabled"', shared)
        self.assertNotIn("RF_CAMIO_CONFIG", shared)
        modules = {"camio": {"config_file": "local/example/camera.yaml"}}
        user = {"calibration_files": ["local/example/calibration/rig.yaml"]}
        private = self.header(features={"ros2": {"foxglove_bind": ADDRESS}}, modules=modules, user=user)
        self.assertIn('RF_CAMIO_CONFIG = "/work/local/example/camera.yaml"', private)
        self.assertIn('RF_CAMIO_RIG = "/work/local/example/calibration/rig.yaml"', private)
        with self.assertRaises(ValueError):
            self.header(modules=modules)
        parts = ["rk-camio", "rk-camio-preview", "rkrobot-scam-source", "rk-camio-rga"]
        self.header(modules={"camio": {**modules["camio"], "install": parts}}, user=user)
        for package in parts:
            with self.assertRaises(ValueError):
                self.header(modules={"camio": {**modules["camio"], "install": [p for p in parts if p != package]}}, user=user)

    def test_generic_camera(self):
        settings = {"inputs": {"config": "local/site/front.yaml"}, "install": ["rk-camio"]}
        lines = self.header(modules={"camio": settings})
        self.assertIn('RF_CAMIO_GENERIC_CONFIG = "/work/local/site/front.yaml"', lines)
        self.assertNotIn("RF_CAMIO_RIG", lines)
        for changes in ({"install": ["rk-camio-preview"]}, {"inputs": {"config": "other.yaml"}},
                        {"config_file": "local/site/vio.yaml"}):
            with self.assertRaises(ValueError):
                self.header(modules={"camio": {**settings, **changes}},
                            user={"calibration_files": ["local/site/rig.yaml"]})

    def test_install_generic_camera_only(self):
        with tempfile.TemporaryDirectory() as tmp, patch("subprocess.run") as run:
            root = Path(tmp)
            (root / "etc").mkdir()
            (root / "etc/group").write_text("video:x:44:\n")
            path = root / "front.yaml"
            for width in (640, 1280):
                content = f"front: {{width: {width}}}".encode()
                path.write_bytes(content)
                station["install"](root, "", "localhost", "disabled", "", "", str(path))
                run.assert_called_once_with(["install", "-D", "-o", "0", "-g", "44", "-m", "0640",
                                             "/dev/stdin", root / "etc/camio/camera.yaml"],
                                            input=content, check=True)
                run.reset_mock()
            path.write_bytes(b"")
            with self.assertRaises(ValueError):
                station["install"](root, "", "localhost", "disabled", "", "", str(path))

    def test_invalid_ros(self):
        for ros in ({"discovery": "other"}, {"dds": {"default": "zenoh"}},
                    {"foxglove": False, "foxglove_bind": ADDRESS},
                    {"foxglove_bind": "0.0.0.0"}, {"foxglove_bind": "host.local"}):
            with self.assertRaises(ValueError):
                self.header(features={"ros2": ros})

    def test_binding(self):
        self.assertEqual(station["vio_address"](CAMERA, RIG), ADDRESS)
        for before, after in ((b"fixture", b"other"), (b"3840", b"1920"), (b"vio", b"front")):
            with self.assertRaises(ValueError):
                station["vio_address"](CAMERA, RIG.replace(before, after))
        with self.assertRaises(ValueError):
            station["vio_address"](CAMERA.replace(ADDRESS.encode(), b"0.0.0.0"), RIG)

    def test_address_events(self):
        render = station["render"]
        self.assertNotIn(station["DISPATCH"], render("rmw_cyclonedds_cpp", "localhost", "disabled"))
        files = render("rmw_cyclonedds_cpp", "localhost", ADDRESS, CAMERA, RIG)
        with tempfile.TemporaryDirectory() as tmp:
            for tool, body in (("ip", 'echo "$IP"'), ("systemctl", 'echo "$@"')):
                path = Path(tmp) / tool
                path.write_text("#!/bin/sh\n" + body)
                path.chmod(0o755)
            for event, ip, action in (("up", " inet ", "start"), ("down", "", "stop"),
                                      ("dhcp4-change", " inet ", "start"), ("pre-up", "", None)):
                out = subprocess.check_output(["sh", "-s", "eth0", event], input=files[station["DISPATCH"]],
                                              env={"PATH": tmp + os.pathsep + os.defpath, "IP": ip})
                units = ["foxglove-bridge.service", "rk-camio-preview@vio.service"]
                expected = [f"--no-block {action} {unit}" for unit in units] if action else []
                self.assertEqual(out.decode().splitlines(), expected)

    def test_local_interface_only_for_local_cyclone(self):
        for rmw, discovery, local in (("rmw_cyclonedds_cpp", "localhost", True),
                                      ("rmw_cyclonedds_cpp", "subnet", False),
                                      ("rmw_fastrtps_cpp", "localhost", False)):
            files = station["render"](rmw, discovery, "disabled")
            self.assertEqual("/etc/ros/cyclonedds-local.xml" in files, local)
            self.assertEqual(b"CYCLONEDDS_URI=" in files["/etc/profile.d/50-ros2.sh"], local)

    def test_offline_generic(self):
        files = {"cat /etc/group": b"video:x:44:test",
                 "stat /etc/camio/camera.yaml": b"Type: regular Mode: 0640 User: 0 Group: 44",
                 "cat /etc/camio/camera.yaml": b"front: {}"}
        info = {"camera_config_sha256": hashlib.sha256(files["cat /etc/camio/camera.yaml"]).hexdigest()}
        with patch.object(verify, "inspect", side_effect=lambda _, key: files.get(key, b"")):
            verify.check_station(None, {"rk-camio"}, info)
            files["cat " + station["DISPATCH"]] = b"start rk-camio-preview@vio.service"
            with self.assertRaisesRegex(ValueError, "unexpected VIO"):
                verify.check_station(None, {"rk-camio"}, info)
            files["cat /etc/camio/camera.yaml"] = b"other: {}"
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                verify.check_station(None, {"rk-camio"}, info)

    def test_offline(self):
        files = station["render"]("rmw_cyclonedds_cpp", "localhost", ADDRESS, CAMERA, RIG)
        info = {"ros_discovery": "localhost", "foxglove": True, "foxglove_service": True,
                "vio_config_sha256": hashlib.sha256(CAMERA).hexdigest(),
                "calibration": {"rig.yaml": hashlib.sha256(RIG).hexdigest()}}
        files["/etc/group"] = b"video:x:44:test\n"

        def inspect(root, command):
            op, path = command.split()
            if op == "cat":
                return files[path]
            if path.endswith(".socket"):
                return b"Type: symlink"
            if path == station["DISPATCH"]:
                return b"Type: regular Mode: 0755 User: 0 Group: 0"
            return b"Type: regular Mode: 0640 User: 0 Group: 44"

        with patch.object(verify, "inspect", inspect):
            verify.check_station(None, {"ros-jazzy-foxglove-bridge"}, info)
            files[station["RIG"]] += b"\n"
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                verify.check_station(None, {"ros-jazzy-foxglove-bridge"}, info)
