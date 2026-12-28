# SPDX-License-Identifier: GPL-3.0-or-later
import tempfile
import unittest
from pathlib import Path

import yaml

from scripts.product import ROOT
from product_fixture import resolve


class SessionTest(unittest.TestCase):
    def config(self, product, **changes):
        base = ROOT / f"tests/fixtures/recipes/{product}.yml"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "session.yml"
            path.write_text(yaml.safe_dump({"extends": [str(base)], **changes}))
            return resolve(path)[1]["local_conf_header"]["zz_rf_product"]

    def test_robot_development_policy(self):
        for product in ("cm5-robot", "cm5-vision", "cm5-robot-ai", "cm5-inference"):
            data = self.config(product)
            self.assertNotIn("features/desktop.inc", data)
            self.assertNotIn("features/gpu.inc", data)
            for field, value in {"HOSTNAME": "robot", "USER": "robot", "NETWORK": 1, "SSH": 1,
                                 "MDNS": 1, "TIME_SYNC": 1, "EXPAND_ROOT": 1, "SUDO": "passwordless",
                                 "FEATURE_DOCKER_USER_ACCESS": 1, "FEATURE_OPENCV_PYTHON": 1,
                                 "FEATURE_ROS2_PYTHON": 1, "FEATURE_ROS2_DDS_DEFAULT": "cyclonedds",
                                 "AUTOLOGIN_SERIAL": 0}.items():
                self.assertIn(f'RF_{field} = "{value}"', data)
            self.assertNotIn("RF_PASSWORD_FILE", data)
            self.assertNotIn("RF_AUTHORIZED_KEYS", data)

    def test_hostname_and_network_overrides(self):
        data = self.config("cm5-robot-ai", system={"hostname": "robot-07"})
        self.assertIn('RF_HOSTNAME = "robot-07"', data)
        self.assertIn('RF_MDNS = "1"', data)
        self.assertNotIn("rkrobot.local", data)
        self.assertNotIn("MDNS_HOSTNAME", data)
        data = self.config("cm5-robot", system={"network": {"mdns": False}})
        self.assertIn('RF_MDNS = "0"', data)
        self.assertIn('RF_NETWORK = "1"', data)
        data = self.config("cm5-robot", system={"network": {"enabled": False}})
        for name in ("NETWORK", "MDNS", "TIME_SYNC", "WIFI"):
            self.assertIn(f'RF_{name} = "0"', data)

    def test_local_name_inherits_product_without_touching_board(self):
        for product in ("cm5-robot", "cm5-robot-ai", "cm5-cli", "cm5-xfce", "cm5-gnome"):
            data = self.config(product, system={"hostname": "rkrobot"})
            self.assertIn('RF_HOSTNAME = "rkrobot"', data)
            self.assertIn('RF_MDNS = "1"', data)
            self.assertEqual(data.count("RF_HOSTNAME ="), 1)

    def test_feature_layers_follow_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "board.yml"
            path.write_text("board: orangepi-cm5-base\n")
            base = resolve(path)[1]
            self.assertNotIn("repos", base)
            data = base["local_conf_header"]["zz_rf_product"]
            self.assertIn('RF_HOSTNAME = "robot"', data)
            self.assertIn('RF_MDNS = "0"', data)
            self.assertIn('RF_USER = ""', data)
            product = ROOT / "tests/fixtures/recipes/cm5-robot-ai.yml"
            path.write_text(yaml.safe_dump({"extends": [str(product)], "features": {
                "ros2": {"enabled": False}, "docker": {"enabled": False}}}))
            product = resolve(path)[1]
            self.assertNotIn("layers/meta-roboforge-ros", product["repos"]["roboforge"]["layers"])
            self.assertNotIn("features/docker.inc", str(product))

    def test_local_products(self):
        for product, mode in [("cm5-cli", "cli"), ("cm5-xfce", "xfce4"), ("cm5-gnome", "gnome")]:
            data = self.config(product)
            self.assertIn(f'RF_FEATURE_DESKTOP_MODE = "{mode}"', data)
            self.assertEqual("features/gpu.inc" in data, mode != "cli")
            self.assertIn('RF_AUTOLOGIN_DESKTOP = "1"', data)
            self.assertIn('RF_AUTOLOGIN_CONSOLE = "1"', data)
            self.assertIn('RF_HOSTNAME = "robot"', data)

    def test_overrides(self):
        data = self.config("cm5-xfce", ssh={"authorized_keys": ["local/a.pub", "local/b.pub"],
                                            "password_authentication": True},
                           user={"password_file": "local/account.hash", "sudo": "password",
                                 "device_access": False, "groups": ["demo"], "autologin": {"serial": True}},
                           system={"locale": "zh_CN.UTF-8", "timezone": "Asia/Shanghai"},
                           features={"gpu": {"enabled": False}, "desktop": {"audio": True}})
        for setting in ['RF_TIMEZONE = "Asia/Shanghai"', 'RF_LOCALE = "zh_CN.UTF-8"',
                        'RF_AUTHORIZED_KEYS = "/work/local/a.pub /work/local/b.pub"',
                        'RF_SUDO = "password"', 'RF_USER_GROUPS = "demo"', 'RF_DEVICE_ACCESS = "0"',
                        'RF_AUTOLOGIN_SERIAL = "1"', 'RF_FEATURE_DESKTOP_AUDIO = "1"']:
            self.assertIn(setting, data)
        self.assertNotIn("features/gpu.inc", data)

    def test_isolation_is_a_product_choice(self):
        self.assertIn("require conf/features/realtime.inc", self.config("cm5-robot-ai"))
        shared = self.config("cm5-robot-ai", features={"realtime": {"mode": "shared"}})
        self.assertNotIn("features/realtime.inc", shared)
        self.assertIn('RF_KERNEL_PROFILE = "rt"', shared)
        with self.assertRaises(ValueError):
            self.config("cm5-robot", features={"realtime": {"mode": "unknown"}})

    def test_calibration_files(self):
        files = ["local/unit/calibration/rig.yaml", "local/calibration/imu-2.yaml"]
        data = self.config("cm5-robot", user={"calibration_files": files})
        self.assertIn('RF_CALIBRATION_FILES = "/work/' + ' /work/'.join(files) + '"', data)
        self.assertNotIn("RF_CALIBRATION_FILES", self.config("cm5-robot"))
        for invalid in (files[0], ["local/unit/network.yaml"], ["local/../calibration/rig.yaml"],
                        ["local/calibration/a.key"], [files[0], "local/calibration/rig.yaml"]):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.config("cm5-robot", user={"calibration_files": invalid})
        with self.assertRaises(ValueError):
            self.config("cm5-robot", user={"name": "", "calibration_files": files})

    def test_network_profiles(self):
        profiles = ["local/lan.nmconnection", "local/site/wlan.nmconnection"]
        data = self.config("cm5-robot", system={"network": {"networkmanager": {"profiles": profiles}}})
        self.assertIn('RF_NETWORK_PROFILES = "/work/local/lan.nmconnection /work/local/site/wlan.nmconnection"', data)
        for names in (["local/../a.nmconnection"], ["local/x/a.nmconnection", "local/a.nmconnection"],
                      ["local/login.hash"], "local/a.nmconnection"):
            with self.assertRaises(ValueError):
                self.config("cm5-robot", system={"network": {"networkmanager": {"profiles": names}}})
        with self.assertRaises(ValueError):
            self.config("cm5-robot", system={"network": {"enabled": False, "networkmanager": {"profiles": profiles}}})

    def test_invalid_selection(self):
        for overlay in ({"features": {"desktop": {"mode": "unsupported"}}},
                        {"features": {"desktop": {"browser": True}}},
                        {"features": {"desktop": True}},
                        {"user": {"name": "root"}}, {"user": {"groups": ["bad group"]}},
                        {"user": {"autologin": True}}, {"user": {"sudo": "password", "password_file": None}},
                        {"system": {"timezone": "../etc"}}, {"system": {"hostname": "robot.local"}},
                        {"system": {"network": {"mdns": "yes"}}}, {"system": {"locale": "zz_ZZ;sh"}},
                        {"ssh": {"password_authentication": False}},
                        {"user": {"password_file": "local/../hash.hash"}},
                        {"ssh": {"enabled": False, "authorized_keys": ["local/file.pub"]}},
                        {"ssh": {"authorized_keys": ["local/../key.pub"]}}):
            with self.subTest(overlay=overlay), self.assertRaises(ValueError):
                self.config("cm5-robot", **overlay)
