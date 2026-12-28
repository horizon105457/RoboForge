# SPDX-License-Identifier: GPL-3.0-or-later
"""Check the product route and run the trusted network deb with no system bus."""
from email.parser import Parser
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from product_fixture import release_version, resolve


RECIPE = ROOT / "layers/meta-roboforge-modules/classes-recipe/roboforge-binary.bbclass"
EXAMPLE = ROOT / "config/network/example.yaml"


class NetworkRoute(unittest.TestCase):
    def test_products_use_release_binary(self):
        for name in ("minimal", "full"):
            with self.subTest(product=name):
                _, overlay = resolve(ROOT / f"config/products/{name}.yml")
                self.assertIn("layers/meta-roboforge-modules", overlay["repos"]["roboforge"]["layers"])
                header = overlay["local_conf_header"]["zz_rf_product"]
                self.assertIn("require conf/features/nm-network-access.inc", header)
                self.assertIn('RF_NM_NETWORK_ACCESS_CONFIG = "/work/config/network/example.yaml"', header)
                self.assertIn('RF_BINARY_MODULES:append = " nm-network-access"', header)
        feature = ROOT / "layers/meta-roboforge-products/conf/features/nm-network-access.inc"
        self.assertIn('/work/config/network/recovery.yaml', feature.read_text())

    def test_public_setup_and_site_replacement(self):
        example = yaml.safe_load(EXAMPLE.read_text())
        self.assertEqual(set(example), {"connections"})
        setup, = example["connections"].values()
        self.assertEqual(setup["type"], "wifi")
        self.assertEqual(setup["ssid"], "RoboForge-Setup")
        self.assertEqual(setup["auth"], {"mode": "wpa-psk", "psk": "RoboForge123"})
        self.assertIs(setup["autoconnect"], True)
        self.assertEqual(setup["autoconnect_priority"], -100)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "site.yml"
            for source in ("local/unit/network.yaml", None):
                data = {"extends": [str(ROOT / "config/products/full.yml")],
                        "system": {"network": {"nm_network_access": {"config_file": source}}}}
                path.write_text(yaml.safe_dump(data))
                header = resolve(path)[1]["local_conf_header"]["zz_rf_product"]
                self.assertNotIn("config/network/example.yaml", header)
                self.assertEqual(header.count("RF_NM_NETWORK_ACCESS_CONFIG ="), int(bool(source)))
                if source:
                    self.assertIn(f'RF_NM_NETWORK_ACCESS_CONFIG = "/work/{source}"', header)

    def test_pinned_release(self):
        source = RECIPE.read_text()
        self.assertIn("inherit roboforge-release", source)
        header = resolve(ROOT / "config/products/full.yml")[1]["local_conf_header"]["zz_rf_product"]
        self.assertIn('RF_BINARY_MODULES:append = " nm-network-access"', header)
        self.assertIn('RF_RELEASE_REPO:pn-nm-network-access = "horizon105457/nm-network-access"', header)
        self.assertNotIn("RF_GIT_", source)

    def test_disabled_module_preserves_native_route(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "overlay.yml"
            site = {"networkmanager": {"profiles": ["local/lan.nmconnection"]},
                    "nm_network_access": {"enabled": False}}
            data = {"extends": [str(ROOT / "config/products/minimal.yml")],
                    "system": {"network": site}}
            path.write_text(yaml.safe_dump(data))
            header = resolve(path)[1]["local_conf_header"]["zz_rf_product"]
            self.assertIn('RF_NETWORK_PROFILES = "/work/local/lan.nmconnection"', header)
            self.assertNotIn("nm-network-access.inc", header)
            self.assertNotIn("RF_NM_NETWORK_ACCESS_CONFIG =", header)
            site["nm_network_access"]["config_file"] = "local/unit/network.yaml"
            path.write_text(yaml.safe_dump(data))
            with self.assertRaises(ValueError):
                resolve(path)
            site["nm_network_access"]["enabled"] = True
            path.write_text(yaml.safe_dump(data))
            header = resolve(path)[1]["local_conf_header"]["zz_rf_product"]
            self.assertIn('RF_NM_NETWORK_ACCESS_CONFIG = "/work/local/unit/network.yaml"', header)
            self.assertIn("nm-network-access.inc", header)

    def test_private_site_install(self):
        image = ROOT / "layers/meta-roboforge-products/recipes-core/images"
        session = (image / "session.inc").read_text()
        inputs, = [line for line in session.splitlines() if line.startswith("RF_SITE_FILES =")]
        self.assertIn("${RF_NM_NETWORK_ACCESS_CONFIG}", inputs)
        self.assertRegex(session, r'(?m)^RF_SITE_FILES:append = .*\$\{RF_NM_NETWORK_ACCESS_RECOVERY\}')
        self.assertIn("/etc/nm-network-access/conf.d/50-recovery.yaml", session)
        self.assertIn("install -Dm600 -o root -g root '${RF_NM_NETWORK_ACCESS_CONFIG}'", session)
        self.assertIn("/etc/nm-network-access/conf.d/90-site.yaml", session)
        self.assertIn("nm-network-config.service nm-network-access.service",
                      (image / "files/configure-system").read_text())


@unittest.skipUnless(os.environ.get("RF_NETWORK_DEB"), "set RF_NETWORK_DEB to a trusted network deb")
class NetworkPackage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        deb = Path(os.environ["RF_NETWORK_DEB"])
        cls.version = release_version("nm-network-access", deb)
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.root = Path(folder.name)
        subprocess.run(["dpkg-deb", "-R", deb, cls.root], check=True)

    def test_package_policy(self):
        control = Parser().parsestr((self.root / "DEBIAN/control").read_text())
        self.assertEqual(control["Package"], "nm-network-access")
        self.assertEqual(control["Version"], self.version)
        self.assertEqual(control["Architecture"], "all")
        for dependency in ("dnsmasq-base", "network-manager", "python3-gi", "python3-dbus"):
            self.assertIn(dependency, control["Depends"])
        default, = self.root.rglob("*.yaml")
        self.assertEqual(default, self.root / "usr/lib/nm-network-access/defaults.yaml")
        config = yaml.safe_load(default.read_text())
        self.assertEqual(config["connections"], {})
        self.assertEqual(config["fallback"], {"enabled": True, "interval": 30, "threshold": 10})
        self.assertNotIn("auth", config["ap"])
        self.assertNotIn("ssid", config["ap"])
        self.assertFalse(list(self.root.rglob("*.nmconnection")))

    def test_install_and_boot(self):
        postinst = (self.root / "DEBIAN/postinst").read_text()
        self.assertIn("deb-systemd-helper enable", postinst)
        self.assertIn("deb-systemd-invoke", postinst)
        self.assertIn("/run/systemd/system", postinst)
        for unit, action in (("nm-network-config", "import"), ("nm-network-access", "watch")):
            self.assertTrue(any("deb-systemd-invoke" in line and unit + ".service" in line
                                for line in postinst.splitlines()), unit)
            path, = self.root.rglob(unit + ".service")
            content = path.read_text()
            self.assertIn("WantedBy=multi-user.target", content)
            self.assertIn("StateDirectoryMode=0700", content)
            self.assertIn("ExecStart=/usr/sbin/nm-network-access " + action, content)
            if action == "watch":
                self.assertIn("Restart=on-failure", content)
                self.assertIn("After=NetworkManager.service nm-network-config.service", content)
            else:
                self.assertIn("Type=oneshot", content)
                self.assertNotIn("ConditionFirstBoot", content)

        units = ["nm-network-config.service", "nm-network-access.service"]
        subprocess.run(["systemctl", "--root", self.root, "--no-reload", "enable", *units],
                       check=True, capture_output=True)
        for unit in units:
            self.assertTrue((self.root / "etc/systemd/system/multi-user.target.wants" / unit).is_symlink())

    def test_public_setup_keyfile(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            recovery = root / "50-recovery.yaml"
            recovery.touch(mode=0o600)
            recovery.write_bytes((EXAMPLE.parent / "recovery.yaml").read_bytes())
            site = root / "90-site.yaml"
            site.touch(mode=0o600)
            site.write_bytes(EXAMPLE.read_bytes())
            probe = """
import runpy, sys, uuid
from pathlib import Path
package, site = map(Path, sys.argv[1:])
module = runpy.run_path(str(package / "usr/sbin/nm-network-access"))
cfg = module["config"](package / "usr/lib/nm-network-access/defaults.yaml",
                       site, site / "state/recovery.yaml")
(name, entry), = cfg["connections"].items()
profile = module["keyfile"](name, entry, str(uuid.uuid4())).splitlines()
for line in ("autoconnect=true", "autoconnect-priority=-100", "mode=infrastructure",
             "ssid=RoboForge-Setup", "key-mgmt=wpa-psk", "psk=RoboForge123"):
    assert line in profile, line
assert cfg["ap"]["ssid"] == "RoboForge-robot"
assert module["ap_settings"](cfg["ap"])[module["SECURITY"]]["psk"] == "12345678"
override = site / "90-site.yaml"
override.write_text("ap: {ssid: lab, auth: {mode: wpa-psk, psk: 'unit-test-only'}}")
cfg = module["config"](package / "usr/lib/nm-network-access/defaults.yaml",
                       site, site / "state/recovery.yaml", action="watch")
assert cfg["connections"] == {}
assert cfg["ap"]["ssid"] == "lab"
assert module["ap_settings"](cfg["ap"])[module["SECURITY"]]["psk"] == "unit-test-only"
"""
            subprocess.run(["/usr/bin/python3", "-IB", "-c", probe, self.root, root], check=True)

    def test_shared_link_and_hotspot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            site = root / "90-site.yaml"
            site.touch(mode=0o600)
            site.write_bytes((ROOT / "config/network/shared-link.yaml").read_bytes())
            probe = """
import runpy, sys, uuid
from pathlib import Path
package, site = map(Path, sys.argv[1:])
module = runpy.run_path(str(package / "usr/sbin/nm-network-access"))
cfg = module["config"](package / "usr/lib/nm-network-access/defaults.yaml",
                       site, site / "state/recovery.yaml")
def render(name):
    return module["keyfile"](name, cfg["connections"][name], str(uuid.uuid4())).splitlines()
wired = render("station-uplink")
for line in ("interface-name=eth0", "autoconnect=true", "autoconnect-priority=150",
             "method=manual", "address1=192.168.76.1/24", "gateway=192.168.76.2",
             "dns=192.168.76.2;"):
    assert line in wired, line
wifi = render("field-uplink")
assert "mode=infrastructure" in wifi and "key-mgmt=wpa-psk" in wifi
assert wifi[wifi.index("[ipv4]")+1] == "method=auto"
assert not any(line.startswith(("gateway=", "dns=")) for line in wifi)
"""
            subprocess.run(["/usr/bin/python3", "-IB", "-c", probe, self.root, root], check=True)

    def test_installed_component(self):
        # Exercise a synthetic site override with the packaged code and defaults.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fragments = root / "conf.d"
            fragments.mkdir()
            site = fragments / "90-site.yaml"
            site.touch(mode=0o600)
            site.write_text("connections:\n  lan: {type: ethernet}\nfallback: {threshold: 2}\n")
            program = self.root / "usr/sbin/nm-network-access"
            defaults = self.root / "usr/lib/nm-network-access/defaults.yaml"
            probe = """
import runpy
import sys
from pathlib import Path
program, defaults, fragments, state = map(Path, sys.argv[1:])
module = runpy.run_path(str(program))
cfg = module["config"](defaults, fragments, state)
assert cfg["connections"]["lan"]["type"] == "ethernet"
assert cfg["fallback"]["interval"] == 30
assert module["Watch"](cfg).limit == 2
assert cfg["ap"]["auth"]["mode"] == "wpa-psk"
assert state.stat().st_mode & 0o777 == 0o600
"""
            result = subprocess.run(["/usr/bin/python3", "-IB", "-c", probe, program, defaults,
                                     fragments, root / "state/recovery.yaml"],
                                    cwd=tmp, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
