# SPDX-License-Identifier: GPL-3.0-or-later
import hashlib
import io
import json
import runpy
import shutil
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import yaml
import verify_sdmmc as verify
from scripts.product import ROOT
from product_fixture import resolve


MINI = "orangepi-cm5-minicore-v2"
MINI_BOARD = ROOT / "config/boards" / (MINI + ".yml")


class Profiles(unittest.TestCase):
    def config(self, product, **values):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "site.yml"
            parent = ROOT / f"config/products/{product}.yml"
            path.write_text(yaml.safe_dump({"extends": [str(parent)], **values}))
            return resolve(path)[1]["local_conf_header"]["zz_rf_product"]

    def test_kernel_and_preemption(self):
        rel = "6.12.69-rf-rk3588-standard"
        self.assertEqual(verify.check_kernel(rel, "CONFIG_PREEMPT=y", rel, "rk3588"), "standard")
        rt = rel.replace("standard", "rt")
        self.assertEqual(verify.check_kernel(rt, "CONFIG_PREEMPT_RT=y", rt, "rk3588"), "rt")
        for name, config, expected in ((rel, "CONFIG_PREEMPT_RT=y", rel), (rt, "", rt), (rel, "", rt)):
            with self.assertRaises(ValueError):
                verify.check_kernel(name, config, expected, "rk3588")

    def test_kernel_family_and_delivery(self):
        for mode, config in (("standard", "CONFIG_PREEMPT=y"), ("rt", "CONFIG_PREEMPT_RT=y")):
            rel = "6.12.69-rf-rk3576-" + mode
            self.assertEqual(verify.check_kernel(rel, config, rel, "rk3576"), mode)
            with self.assertRaises(ValueError):
                verify.check_kernel(rel, config, rel, "rk3588")
        legacy = dict(dtb="rk3588s-orangepi-cm5-minicore.dtb")
        info = dict(legacy, soc_family="rk3588", soc="rk3588s", som="orangepi-cm5",
                    model_platform="rk3588", bsp_variant="uart1", kernel_profile="rt")
        for record in (legacy, info):
            verify.check_board_metadata(record, MINI, "uart1", "rt")
        for record in (dict(legacy, soc="rk3588s"), dict(info, soc="rk3576"),
                       dict(info, bsp_variant="i2c5"), dict(info, kernel_profile="standard"),
                       dict(info, model_platform="rk3576"), dict(info, dtb="wrong.dtb")):
            with self.assertRaises(ValueError):
                verify.check_board_metadata(record, MINI, "uart1", "rt")

    def test_shared_inventory_and_identity(self):
        packages = set("sshd-regen-keys network-manager avahi-daemon libnss-mdns proxy-manager "
                       "nm-network-access sudo expand-on-first-boot".split())
        info = dict(modules=["nm-network-access", "proxy-manager"], ssh_host_mode="firstboot", ssh_login_mode="build", ssh_password=True, bmap_sha256="test")
        files = {"cat /etc/machine-id": b"uninitialized"}
        with patch.object(verify, "inspect", side_effect=lambda _, key: files.get(key, b"")):
            verify.check_product(None, packages, info, "none", "rt")
            verify.check_product(None, {"sshd-regen-keys"}, dict(info, modules=[]), "cli", "standard")
            for bad in (packages - {"sudo"}, packages | {"rkrobot-yolo-model"}, packages | {"ros-jazzy-foo"}):
                with self.assertRaises(ValueError):
                    verify.check_product(None, bad, info, "none", "rt")
            for change in ({"ssh_password": False}, {"ssh_host_mode": "build"}, {"ssh_host_mode": "provisioned"}):
                with self.assertRaises(ValueError):
                    verify.check_product(None, packages, {**info, **change}, "none", "rt")
            with self.assertRaises(ValueError):
                verify.check_product(None, packages, info, "gnome", "rt")
            files["cat /etc/machine-id"] = b"1" * 32
            with self.assertRaises(ValueError):
                verify.check_product(None, packages, info, "none", "rt")

    def test_full_inventory_by_platform(self):
        common = set("""sshd-regen-keys network-manager avahi-daemon libnss-mdns proxy-manager
            nm-network-access sudo expand-on-first-boot ros-jazzy-ros-base ros-jazzy-ros2-control
            ros-jazzy-ros2-controllers ros-jazzy-rmw-zenoh-cpp ros-jazzy-foxglove-bridge libopencv-dev
            docker.io gnome-shell gdm3 libgstreamer1.0-dev dronecan-tool python3-dronecan
            rkrobot-libcanard-dev telemetry-agent""".split())
        cm5 = set("""roboforge-cm5-realtime rockchip-gpu-firmware rk-camio-full rkrobot-yolo
            rkrobot-llm rockchip-rknn-lite2 gstreamer1.0-rockchip1""".split())

        modules = ["nm-network-access", "proxy-manager", "telemetry-agent"]
        software = dict(modules=modules, ssh_host_mode="firstboot", ssh_login_mode="build",
                        ssh_password=True, bmap_sha256="test")
        accelerated = dict(software, modules=modules + ["camio"])

        def inspect(_, key):
            if key == "cat /etc/machine-id":
                return b"uninitialized"
            return b"Type: symlink" if key.endswith(("/docker.service", "/containerd.service")) else b""

        with patch.object(verify, "inspect", side_effect=inspect), patch.object(verify, "check_development_policy"):
            verify.check_product(None, common, software, "gnome", "rt")
            verify.check_product(None, common | cm5, accelerated, "gnome", "rt")
            for invalid in (common - {"gnome-shell"}, common - {"dronecan-tool"}, *(common | {p} for p in cm5)):
                with self.assertRaises(ValueError):
                    verify.check_product(None, invalid, software, "gnome", "rt")
            with self.assertRaises(ValueError):
                verify.check_product(None, common, accelerated, "gnome", "rt")

    def test_hardware_sources_keep_image_selection(self):
        config = self.config("full")
        image = " ".join(line for line in config.splitlines() if line.startswith("IMAGE_INSTALL:append"))
        for name in ("camio", "rkrobot-yolo", "rkrobot-llm"):
            self.assertNotIn(f'RF_BINARY_MODULES:append = " {name}"', config)
            self.assertIn(f"RF_GIT_URI_{name} =", config)
            self.assertIn("rk-camio-full" if name == "camio" else name, image)

    def test_shared_profiles(self):
        minimal, full = [self.config(p) for p in ("minimal", "full")]
        for data in (minimal, full, self.config("full-yr7635")):
            self.assertNotIn("telemetry-receiver", data)
            for key, value in dict(USER="robot", HOSTNAME="robot", KERNEL_PROFILE="rt",
                                   LOCALE="C.UTF-8", TIMEZONE="UTC", SPLIT_BOOT=1, MDNS=1, WIFI=1, NM_NETWORK_ACCESS=1, SUDO="passwordless",
                                   SSH=1, SSH_PASSWORD=1, SSH_HOST_MODE="firstboot", SSH_LOGIN_MODE="build", SSH_CLIENT_ALIAS="robot",
                                   AUTOLOGIN_SERIAL=0, AUTOLOGIN_CONSOLE=0, AUTOLOGIN_DESKTOP=0).items():
                self.assertIn(f'RF_{key} = "{value}"', data)
            self.assertIn("proxy-manager", data)
            self.assertIn('RF_PASSWORD_RECIPE = "/work/config/products/minimal.yml"', data)
            self.assertNotIn("RF_HW_IMU", data)
            self.assertNotIn("camera-iq-ov13855", data)
            for key in ("AUTHORIZED_KEYS", "PASSWORD_FILE", "HOST_KEY", "INPUT_BUNDLE"):
                self.assertNotIn("RF_" + key + " =", data)
        self.assertIn('RF_FEATURES = ""', minimal)
        for flag, value in dict(DESKTOP_MODE="gnome", DESKTOP_BROWSER=0, DESKTOP_AUDIO=0,
                                GPU_ENABLED=1, GSTREAMER_DEVELOPMENT=1, MULTIMEDIA_DEVELOPMENT=1,
                                NPU_DEVELOPMENT=1, NPU_PYTHON=1, ROS2_DDS_DEFAULT="cyclonedds",
                                ROS2_DDS_IMPLEMENTATIONS="fastdds cyclonedds zenoh").items():
            self.assertIn(f'RF_FEATURE_{flag} = "{value}"', full)
        self.assertEqual(full.split("IMAGE_INSTALL:append")[-1].count("telemetry-agent"), 1)
        self.assertNotIn("RF_GIT_URI_telemetry-agent", full)
        self.assertNotIn("telemetry-agent", self.config("full", modules={"telemetry-agent": {"enabled": False}}))
        for name in ("telemetry-agent", "python3-dronecan", "rkrobot-libcanard-dev", "gpu.inc", "desktop.inc"):
            self.assertIn(name, full)
            self.assertNotIn(name, minimal)
        for item in ("opencv.inc", "ros2.inc", "docker.inc", "realtime.inc", "rk-camio-full", "rkrobot-yolo", "rkrobot-llm"):
            self.assertNotIn(item, minimal)
            self.assertIn(item, full)

    def test_full_platforms(self):
        cm5 = self.config("full")
        yr = self.config("full-yr7635")
        def shared(config):
            return sorted(line for line in config.splitlines()
                          if line.startswith(("RF_FEATURE_ROS2_", "RF_FEATURE_DOCKER_", "RF_FEATURE_APT_",
                                              "RF_FEATURE_DESKTOP_", "RF_FEATURE_OPENCV_", "RF_FEATURE_GSTREAMER_"))
                          and not line.startswith("RF_FEATURE_GSTREAMER_HARDWARE"))
        self.assertEqual(shared(cm5), shared(yr))
        for config in (cm5, yr):
            for item in ("telemetry-agent", "dronecan-tool", "python3-dronecan", "rkrobot-libcanard-dev",
                         'RF_FEATURE_DESKTOP_MODE = "gnome"', 'RF_FEATURE_ROS2_DDS_DEFAULT = "cyclonedds"'):
                self.assertIn(item, config)
        self.assertIn('RF_FEATURE_GSTREAMER_HARDWARE = "0"', yr)
        self.assertIn('RF_FEATURE_GSTREAMER_HARDWARE = "1"', cm5)
        for item in ("rk-camio-full", "rkrobot-yolo", "rkrobot-llm", "realtime.inc", "gpu.inc",
                     "npu.inc", "multimedia.inc", "orangepi-cm5"):
            self.assertNotIn(item, yr)
        self.assertIn('RF_FEATURES = "apt gstreamer opencv ros2 docker desktop"', yr)
        isolated = self.config("full-yr7635", features={"realtime": {"mode": "isolated"}})
        self.assertIn("require conf/features/realtime.inc", isolated)
        self.assertNotIn("orangepi-cm5", isolated)

    def test_network_time_defaults_and_opt_out(self):
        for product in ("minimal", "full"):
            with self.subTest(product=product):
                defaults = self.config(product).splitlines()
                self.assertIn('RF_NETWORK = "1"', defaults)
                self.assertIn('RF_TIME_SYNC = "1"', defaults)
                disabled = self.config(product, system={"network": {"time_sync": False}}).splitlines()
                self.assertIn('RF_NETWORK = "1"', disabled)
                self.assertIn('RF_TIME_SYNC = "0"', disabled)

    @unittest.skipUnless(shutil.which("systemctl"), "offline enable requires systemctl")
    def test_time_sync_image_files(self):
        image = ROOT / "layers/meta-roboforge-products/recipes-core/images"
        session = (image / "session.inc").read_text()
        self.assertIn("systemd-timesyncd' if d.getVar('RF_TIME_SYNC') == '1'", session)
        self.assertIn("time_sync='${RF_TIME_SYNC}'", session)
        # Run only the time branch, redirecting file writes and service links
        # into an empty fixture. No daemon, host service or network access.
        script = (image / "files/configure-system").read_text()
        start = script.index('if [ "$time_sync" = 1 ]; then')
        branch = script[start:script.index("\nfi\n", start) + 4].replace("/etc/", "./etc/")
        command = 'set -eu\nsystemctl() { command systemctl --root="$PWD" "$@"; }\n' + branch
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            unit = root / "usr/lib/systemd/system/systemd-timesyncd.service"
            unit.parent.mkdir(parents=True)
            unit.write_text("[Install]\nWantedBy=sysinit.target\n")
            unit.with_name("sysinit.target").touch()
            policy = root / "etc/systemd/timesyncd.conf.d/60-roboforge.conf"
            link = root / "etc/systemd/system/sysinit.target.wants" / unit.name
            clock = root / "var/lib/systemd/timesync/clock"
            clock.parent.mkdir(parents=True)
            clock.touch()
            stamp = clock.stat().st_mtime_ns
            for enabled in ("0", "1", "1"):
                subprocess.run(["sh", "-c", command], cwd=root, check=True,
                               env={"time_sync": enabled}, capture_output=True)
                self.assertEqual(link.is_symlink(), enabled == "1")
                self.assertEqual(policy.exists(), enabled == "1")
                self.assertEqual(clock.stat().st_mtime_ns, stamp)
                if enabled == "1":
                    self.assertEqual(policy.read_text(), "[Time]\nPollIntervalMaxSec=256\n")
                    subprocess.run(["systemctl", "--root", tmp, "is-enabled", "--quiet", unit.name],
                                   check=True)

    def test_wifi_powersave_selection(self):
        for product in ("minimal", "full"):
            self.assertNotIn("RF_WIFI_POWERSAVE", self.config(product))
            for policy, value in (("disable", "2"), ("enable", "3")):
                net = {"networkmanager": {"wifi_powersave": policy}}
                self.assertIn(f'RF_WIFI_POWERSAVE = "{value}"', self.config(product, system={"network": net}))
        for policy in ("off", "2", 2, False, None, "enable\nextra"):
            with self.assertRaisesRegex(ValueError, "wifi_powersave"):
                self.config("full", system={"network": {"networkmanager": {"wifi_powersave": policy}}})
        for key in ("enabled", "wifi"):
            with self.assertRaisesRegex(ValueError, "wifi_powersave"):
                self.config("full", system={"network": {key: False, "networkmanager": {"wifi_powersave": "disable"}}})

    def test_wifi_powersave_delivery(self):
        script = (ROOT / "layers/meta-roboforge-products/recipes-core/images/files/configure-system").read_text()
        self.assertIn("/etc/NetworkManager/conf.d/zz-roboforge-wifi.conf", script)
        self.assertIn("NetworkManager --print-config", script)
        with patch.object(verify, "inspect", return_value=b""):
            verify.check_wifi_powersave(None, "")
            with self.assertRaisesRegex(ValueError, "mismatch"):
                verify.check_wifi_powersave(None, "2")
        with patch.object(verify, "inspect", return_value=b"[connection]\nwifi.powersave=2\n"):
            verify.check_wifi_powersave(None, "2")
            with self.assertRaisesRegex(ValueError, "mismatch"):
                verify.check_wifi_powersave(None, "3")
            with self.assertRaisesRegex(ValueError, "unexpected"):
                verify.check_wifi_powersave(None, "")

    def test_local_recipe_can_add_a_pinned_module(self):
        source = dict(build="debian", branch="main",
                      commit="1" * 40, architecture="all")
        local = self.config("full", modules={"sample-agent": {"enabled": True, "github": "example/sample", "source": source}})
        self.assertIn("RF_GIT_REV_sample-agent", local)
        self.assertNotIn("sample-agent", self.config("full"))
        self.assertEqual(self.config("full"), self.config("full", modules={"sample-agent": {"github": "example/sample"}}))

    def test_docker_and_desktop_defaults(self):
        script = (ROOT / "layers/meta-roboforge-products/recipes-core/images/files/configure-system").read_text()
        docker = script.split("<<'DOCKER'\n")[1].split("\nDOCKER")[0]
        with patch.object(verify, "inspect", return_value=docker.encode()):
            verify.check_development_policy(None, {})
        with patch.object(verify, "inspect", return_value=b"{}"):
            with self.assertRaisesRegex(ValueError, "Docker"):
                verify.check_development_policy(None, {})
        self.assertIn("enable-animations=false", script)
        self.assertIn("gnome-xorg.desktop", script)

    def test_personalized_gnome(self):
        settings = self.config("full", system={"locale": "zh_CN.UTF-8", "timezone": "Asia/Shanghai"},
                               user={"password_file": "local/test.hash", "autologin": {"desktop": True}},
                               ssh={"password_authentication": True, "authorized_keys": ["local/test.pub"]})
        for field in ('LOCALE = "zh_CN.UTF-8"', 'TIMEZONE = "Asia/Shanghai"', 'SSH_PASSWORD = "1"',
                      'AUTOLOGIN_DESKTOP = "1"', 'FEATURE_DESKTOP_MODE = "gnome"',
                      'PASSWORD_FILE = "/work/local/test.hash"'):
            self.assertIn("RF_" + field, settings)

    def test_password_override_and_stdin(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            parent = Path(tmp) / "parent.yml"
            site = Path(tmp) / "site.yml"
            parent.write_text(yaml.safe_dump({"extends": [str(ROOT / "config/products/full.yml")],
                                              "user": {"password_file": "local/unit.hash"}}))
            value = "sample-'$" + "{USER} # & !"
            site.write_text(yaml.safe_dump({"extends": ["parent.yml"], "user": {"password": value}}))
            header = resolve(site)[1]["local_conf_header"]["zz_rf_product"]
            self.assertIn(f'RF_PASSWORD_RECIPE = "/work/{site.relative_to(ROOT)}"', header)
            self.assertNotIn(value, header)
            self.assertNotIn("RF_PASSWORD_FILE", header)
            helper = ROOT / "layers/meta-roboforge-products/recipes-core/images/files/set-login-password"
            with patch("subprocess.run") as run:
                runpy.run_path(str(helper))["install"](site, "/target", "robot")
                run.assert_called_once_with(["chroot", "/target", "/usr/sbin/chpasswd"],
                                            input=("robot:" + value + "\n").encode(), check=True)

    def test_password_validation(self):
        for invalid in ("", None, 1234, True, "a\nb", "a\rb", "a\0b"):
            with self.assertRaisesRegex(ValueError, "user.password"):
                self.config("minimal", user={"password": invalid})
        with self.assertRaisesRegex(ValueError, "choose"):
            self.config("full", user={"password": "example", "password_file": "local/unit.hash"})
        self.assertIn('RF_SSH_PASSWORD = "0"', self.config("minimal", ssh={"password_authentication": False}))
        for bad in ({"password_authentication": "yes"},
                    {"enabled": False, "password_authentication": True}):
            with self.assertRaises(ValueError):
                self.config("minimal", ssh=bad)

    def test_model_verification(self):
        payload = b"model data"
        meta = json.dumps({"platform": "rk3588", "runtime": "2.5.0", "revision": 1,
                           "artifacts": {"model.rknn": {"bytes": len(payload),
                                         "sha256": hashlib.sha256(payload).hexdigest()}}}).encode()
        with patch.object(verify, "inspect", return_value=meta.replace(b"2.5.0", b"2.3.2")):
            with self.assertRaisesRegex(ValueError, "manifest"):
                verify.check_models("fs", {"rkrobot-yolo-model": "1.0"}, "rk3588")
        version = "1.0+r1." + hashlib.sha256(meta).hexdigest()[:12]
        with patch.object(verify, "inspect", return_value=meta), patch.object(verify.subprocess, "Popen") as proc:
            reader = proc.return_value.__enter__.return_value
            reader.wait.return_value = 0
            reader.stdout = io.BytesIO(payload)
            verify.check_models("fs", {"rkrobot-yolo-model": version}, "rk3588")
            reader.stdout = io.BytesIO(payload[::-1])
            with self.assertRaisesRegex(ValueError, "payload mismatch"):
                verify.check_models("fs", {"rkrobot-yolo-model": version}, "rk3588")
            with self.assertRaisesRegex(ValueError, "revision"):
                verify.check_models("fs", {"rkrobot-yolo-model": "1.0"}, "rk3588")

    def test_user_workspace(self):
        owner = b"Type: directory Mode: 0700 User: 1001 Group: 1010"
        files = {"cat /etc/passwd": b"operator:x:1001:1010::/home/operator:/bin/bash"}
        for name in ("apps", "dev", "data", ".config", ".local", ".local/bin"):
            files["stat /home/operator/" + name] = owner
        with patch.object(verify, "inspect", lambda root, cmd: files.get(cmd, b"")):
            verify.check_home(None, "operator", False)
            with self.assertRaisesRegex(ValueError, "models"):
                verify.check_home(None, "operator", True)
            files["stat /home/operator/models"] = owner
            verify.check_home(None, "operator", True)
            files["stat /home/operator/data/calibration"] = owner
            path = "/home/operator/data/calibration/rig.yaml"
            files["stat " + path] = b"Type: regular Mode: 0600 User: 1001 Group: 1010"
            files["cat " + path] = b"sample: true"
            info = {"rig.yaml": hashlib.sha256(files["cat " + path]).hexdigest()}
            verify.check_home(None, "operator", True, info)
            files["cat " + path] = b"sample: false"
            with self.assertRaisesRegex(ValueError, "calibration mismatch"):
                verify.check_home(None, "operator", True, info)
            files["stat /home/operator/.local/bin"] = owner.replace(b"0700", b"0755")
            with self.assertRaisesRegex(ValueError, ".local/bin"):
                verify.check_home(None, "operator", True)
            files["stat /home/operator/.local/bin"] = b"Type: directory Mode: 0700 User: 0 Group: 0"
            with self.assertRaisesRegex(ValueError, ".local/bin"):
                verify.check_home(None, "operator", True)

    def test_soc_is_not_a_board(self):
        for profile in ("standard", "rt"):
            kas, result = resolve(ROOT / f"tests/fixtures/recipes/rk3576-{profile}.yml")
            self.assertEqual(kas, "kas/rk3576-soc.yml")
            self.assertEqual(result["target"], "linux-rockchip")
            header = result["local_conf_header"]["zz_rf_product"]
            self.assertIn(f'RF_KERNEL_PROFILE = "{profile}"', header)
            self.assertNotIn("RF_ROOT_PARTUUID", header)
        for target in ("image", "uboot", "dtb", "rootfs"):
            with self.assertRaisesRegex(ValueError, "does not provide"):
                self.config("minimal", board="rk3576-soc", build={"target": target})

    def test_preemption_does_not_select_cpu_isolation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "kernel.yml"
            data = {"board": "rk3576-soc", "build": {"target": "kernel"},
                    "kernel": {"preemption": "rt"}, "features": {"realtime": {"mode": "shared"}}}
            path.write_text(yaml.safe_dump(data))
            header = resolve(path)[1]["local_conf_header"]["zz_rf_product"]
            self.assertIn('RF_KERNEL_PROFILE = "rt"', header)
            self.assertNotIn("features/realtime.inc", header)
            data["features"]["realtime"]["mode"] = "isolated"
            path.write_text(yaml.safe_dump(data))
            with self.assertRaisesRegex(ValueError, "unsupported realtime mode"):
                resolve(path)

    def test_carriers_share_only_the_module(self):
        for name in ("orangepi-cm5-base", MINI):
            data = yaml.safe_load((ROOT / f"config/boards/{name}.yml").read_text())
            self.assertEqual(data["extends"], ["include/orangepi-cm5.yml"])
            kas = yaml.safe_load((ROOT / data["kas"]).read_text())
            self.assertEqual(kas["machine"], name)
            self.assertEqual(kas["header"]["includes"][0]["file"], "kas/rockchip.yml")
        self.assertNotIn("machine", yaml.safe_load((ROOT / "kas/rockchip.yml").read_text()))

    def test_default_board_is_self_contained(self):
        for product in ("minimal", "full"):
            base, cfg = resolve(ROOT / f"config/products/{product}.yml")
            self.assertEqual(base, "kas/cm5.yml")
            self.assertNotIn("minicore", str(cfg))
            with self.assertRaises(ValueError):
                self.config(product, hardware={"imu": True})
        with self.assertRaisesRegex(ValueError, "unknown board"):
            self.config("minimal", board="missing-board")

    def test_nested_bsp_defaults(self):
        with tempfile.TemporaryDirectory() as tmp, patch("scripts.product.ROOT", Path(tmp)):
            root = Path(tmp)
            boards = root / "config/boards"
            boards.mkdir(parents=True)
            (root / "config/default.yml").symlink_to(ROOT / "config/default.yml")
            (root / "layers").symlink_to(ROOT / "layers")
            parent = ROOT / "config/boards/orangepi-cm5-base.yml"
            (boards / "family.yml").write_text(f"extends: ['{parent}']\nhardware: {{sensor: false}}\n")
            (boards / "example.yml").write_text(
                "extends: [family.yml]\nkas: kas/example.yml\nhardware: {sensor: true, led: true}\n")
            product = root / "product.yml"
            product.write_text("board: example\nhardware: {led: false}\nbuild: {target: dtb}\n")
            base, config = resolve(product)
            self.assertEqual(base, "kas/example.yml")
            self.assertEqual(config["target"], "linux-dtb-rockchip")
            values = config["local_conf_header"]["zz_rf_product"]
            self.assertIn('RF_HW_SENSOR = "1"', values)
            self.assertIn('RF_HW_LED = "0"', values)

    @unittest.skipUnless(MINI_BOARD.is_file(), "optional BSP configuration absent")
    def test_bsp_is_independent_of_product(self):
        board = MINI
        fixture = ROOT / "tests/fixtures/recipes/cm5-minicore.yml"
        base, _ = resolve(fixture)
        self.assertEqual(base, "kas/minicore.yml")
        repo = yaml.safe_load((ROOT / base).read_text())["repos"]["minicore"]
        self.assertRegex(repo["commit"], r"^[0-9a-f]{40}$")
        self.assertEqual(repo["path"], "layers/meta-minicore")
        for product in ("minimal", "full"):
            private = self.config(product, board=board)
            self.assertIn('RF_HW_IMU = "1"', private)
            self.assertEqual("camera-iq-ov13855" in private, product != "minimal")
            self.assertIn('RF_HW_IMU = "0"', self.config(product, board=board, hardware={"imu": False}))
        self.assertIn("camera-iq-ov13855", self.config(
            "full", board=board, modules={"camio": {"install": ["rk-camio-csi-isp30"]}}))
        self.assertNotIn("camera-iq-ov13855", self.config(
            "full", board=board, modules={"camio": {"install": ["rk-camio"]}}))

    def test_boot_policy_override(self):
        for board in ["orangepi-cm5-base"] + ([MINI] if MINI_BOARD.is_file() else []):
            self.assertNotIn("RF_UBOOT_POLICY", self.config("minimal", board=board))
            for mode in ("standard", "unattended", "debug"):
                config = self.config("minimal", board=board, uboot={"policy": mode})
                settings = [line for line in config.splitlines() if line.startswith("RF_UBOOT_POLICY")]
                self.assertEqual(settings, [f'RF_UBOOT_POLICY = "{mode}"'])
                self.assertNotIn("RF_BOOTDELAY", config)
                self.assertNotIn("RF_BOOT_TARGETS", config)

    def test_invalid_boot_policy(self):
        for value in (-2, -1, 0, 1, 3, False, True, "-2", "0", "1", 1.5, None, [], {},
                      "", "DEBUG", "debug ", "unknown", "debug\nRF_BOOTDELAY = 9", "${RF_BOOTDELAY}"):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "uboot.policy"):
                self.config("full", uboot={"policy": value})
        for key in ("bootdelay", "boot_targets", "bootcmd"):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "unknown uboot field"):
                self.config("minimal", uboot={key: 1})
        with self.assertRaisesRegex(ValueError, "does not provide a bootloader"):
            self.config("minimal", board="arm64", build={"target": "rootfs"}, uboot={"policy": "debug"})

    def test_private_profiles(self):
        result = self.config("minimal", system={"network": {"wifi": False}}, user={"sudo": "disabled"})
        self.assertNotIn("nm-network-access.inc", result)
        self.assertIn('RF_NM_NETWORK_ACCESS = "0"', result)
        self.assertIn('RF_SUDO = "disabled"', result)
        for data in ({"ssh": {"login_key": "local/host.key", "host_key": "local/host.key"}},
                     {"ssh": {"login_key": "local/../login.key"}},
                     {"ssh": {"host_key": "local/../host.key"}},
                     {"ssh": {"host_key": "local/host.key", "authorized_keys": ["local/host.key.pub"]}},
                     {"ssh": {"host_key": "local/host.key", "enabled": False}},
                     {"system": {"network": {"nm_network_access": {"config_file": "site.yaml"}}}},
                     {"system": {"network": {"wifi": False, "nm_network_access": {"config_file": "local/site.yaml"}}}},
                     {"modules": {"telemetry-agent": {"source": {"commit": "main"}}}},
                     {"modules": {"telemetry-agent": {"source": {"uri": "git://user:pass@host/repo"}}}}):
            with self.subTest(data=data), self.assertRaises(ValueError):
                self.config("full", **data)

    def test_finish_is_limited_to_an_incomplete_image(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            recipe = root / "config/products/full.yml"
            recipe.parent.mkdir(parents=True)
            recipe.touch()
            script = root / "build.sh"
            script.write_bytes((ROOT / "build.sh").read_bytes())
            work = root / "build"
            images = work / "tmp/deploy/images/board"
            images.mkdir(parents=True)
            marker = work / ".roboforge-workspace"
            image = images / "test.wic"
            image.write_bytes(b"fixture")

            def reject(message):
                result = subprocess.run(["bash", script, "finish", "full"], capture_output=True,
                                        env={"PATH": "/usr/bin:/bin"}, text=True)
                self.assertIn(message, result.stderr)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(image.read_bytes(), b"fixture")

            marker.write_text("build full some-package\n")
            reject("no matching")
            marker.write_text("build full \n")
            reject("unexported Wic")
            (images / "test.wic.bmap").write_bytes(b"fixture")
            (images / "roboforge.json").write_text("{}")
            scripts = root / "scripts"
            scripts.mkdir()
            reject("missing or unsafe job")
            (work / "product.yml").touch()
            (scripts / "product.py").write_text("pass")
            exporter = scripts / "delivery.py"
            exporter.write_text("raise SystemExit('export failed')")
            reject("export failed")
            self.assertFalse((work / ".roboforge-exported").exists())
            result = subprocess.run(["bash", script, "build", "full"], capture_output=True, text=True)
            self.assertIn("unexported Wic found", result.stderr)
            exporter.write_text("pass")
            subprocess.run(["bash", script, "finish", "full"], check=True)
            reject("unexported Wic")
            image.write_bytes(b"new fixture")
            exporter.write_text("raise SystemExit('retry')")
            result = subprocess.run(["bash", script, "finish", "full"], capture_output=True, text=True)
            self.assertIn("retry", result.stderr)

    def test_retired_names_cannot_build(self):
        for args in (["show", "custom"], ["plan", "custom"], ["build", "custom"],
                     ["plan", "base"], ["show", "cm5-robot"], ["build", "development"],
                     ["build", "telemetry"], ["fixture", "build", "base"]):
            result = subprocess.run([ROOT / "build.sh", *args], capture_output=True,
                                    env={"PATH": "/usr/bin:/bin"})
            self.assertEqual(result.returncode, 2)
        subprocess.run(["sh", "-n", ROOT / "layers/meta-roboforge-products/recipes-core/images/files/configure-system"],
                       check=True)

    def test_first_boot_host_service(self):
        files = {"cat /usr/lib/systemd/system/sshd-regen-keys.service": b"ExecStart=/usr/bin/ssh-keygen -A"}
        with patch.object(verify, "inspect", side_effect=lambda _, key: files.get(key, b"")):
            verify.check_host_identity(None, None)
            files["stat /etc/systemd/system/sshd-regen-keys.service.d/70-device.conf"] = b"fixed"
            with self.assertRaises(ValueError):
                verify.check_host_identity(None, None)
            files.clear()
            with self.assertRaises(ValueError):
                verify.check_host_identity(None, None)

    def test_public_identity_verification(self):
        key = b"ssh-ed25519 fixture"
        filename = b"ssh_host_ed25519_key"
        attrs = b"Type: regular Mode: 0600\nUser: 0 Group: 0"
        files = {
            "ls -p /etc/ssh": b"/1/100600/0/0/" + filename + b"/123/\n/2/100644/0/0/" + filename + b".pub/54/",
            "stat /etc/ssh/ssh_host_ed25519_key": attrs,
            "cat /etc/ssh/ssh_host_ed25519_key.pub": key,
            "cat /etc/ssh/sshd_config.d/10-roboforge.conf": b"HostKey /etc/ssh/ssh_host_ed25519_key",
            "cat /etc/systemd/system/sshd-regen-keys.service.d/70-device.conf":
                b"ExecStart=/usr/bin/test -s /etc/ssh/ssh_host_ed25519_key",
            "stat /etc/systemd/system/multi-user.target.wants/nm-network-access.service": b"Type: symlink",
            "stat /etc/systemd/system/multi-user.target.wants/nm-network-config.service": b"Type: symlink",
            "stat /usr/lib/nm-network-access/defaults.yaml": b"Type: regular",
            "stat /usr/bin/proxy-manager": b"Type: regular",
            "stat /etc/profile.d/proxy-manager.sh": b"Type: regular",
            "stat /usr/share/rkrobot/proxy-shell.sh": b"Type: regular",
            "stat /etc/proxy-manager/proxy-manager.conf": b"Type: regular",
            "cat /etc/passwd": b"operator:x:1000:1000::/home/operator:/bin/bash",
            "cat /etc/ssh/authorized_keys/operator": b"ssh-ed25519 login",
            "stat /etc/nm-network-access/conf.d/90-site.yaml": attrs,
        }
        packages = dict.fromkeys("sshd-regen-keys network-manager nm-network-access proxy-manager avahi-daemon libnss-mdns".split())
        with tempfile.TemporaryDirectory() as tmp, patch.object(verify, "inspect", lambda root, cmd: files[cmd]):
            public = Path(tmp) / "user.pub"
            public.write_bytes(key)
            verify.check_host_identity(None, public)
            with self.assertRaises(ValueError):
                verify.check_host_identity(None, None)
            public.write_bytes(b"ssh-ed25519 login")
            with self.assertRaises(ValueError):
                verify.check_host_identity(None, public)
            verify.check_access(None, packages, "operator", public)
            files["stat /etc/nm-network-access/conf.d/90-site.yaml"] = b"Type: regular Mode: 0644"
            with self.assertRaises(ValueError):
                verify.check_access(None, packages, "operator", public)
