# SPDX-License-Identifier: GPL-3.0-or-later
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from product_fixture import resolve
from unittest.mock import patch

import yaml

import verify_sdmmc as verify
from scripts import init_local, product


@unittest.skipUnless(shutil.which("ssh-keygen"), "needs OpenSSH")
class LocalIdentityTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=product.ROOT)
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name) / "home"
        self.home.mkdir()
        self.root = Path(tmp.name) / "project"
        self.site = self.root / "local/board"
        self.client = self.home / ".roboforge/board"
        self.recipe = self.root / "config/recipes/local-board.yml"
        self.script = self.root / "scripts/init_local.py"
        self.script.parent.mkdir(parents=True)
        shutil.copyfile(init_local.__file__, self.script)
        (self.root / "config/products").mkdir(parents=True)
        for name in ("boards", "overlays", "default.yml", "modules.yml"):
            (self.root / "config" / name).symlink_to(product.ROOT / "config" / name)
        for name in ("boards.py", "modules.py", "product.py"):
            shutil.copyfile(product.ROOT / "scripts" / name, self.script.parent / name)
        (self.root / "layers").symlink_to(product.ROOT / "layers")
        (self.root / "config/network").mkdir()
        shutil.copyfile(product.ROOT / "config/network/recovery.yaml", self.root / "config/network/recovery.yaml")
        shutil.copyfile(product.ROOT / "config/products/minimal.yml", self.root / "config/products/minimal.yml")

    def invoke(self, *options, success=True, home=None, product_name="minimal"):
        result = subprocess.run(
            [sys.executable, "-B", "-m", "scripts.init_local", product_name, "board", *options],
            cwd=self.root, env={**os.environ, "HOME": str(home or self.home)},
            stdin=subprocess.DEVNULL, capture_output=True)
        self.assertEqual(result.returncode == 0, success, result.stderr)
        return result

    def test_fixed_local_identity_and_exclusive_creation(self):
        self.invoke()
        data = yaml.safe_load(self.recipe.read_text())
        self.assertEqual(data["extends"], ["../products/minimal.yml"])
        self.assertEqual(data["system"]["hostname"], "board")
        self.assertEqual(data["user"]["name"], "robot")
        self.assertEqual(data["user"]["sudo"], "password")
        self.assertTrue(len(data["user"]["password"]) == 24)
        self.assertEqual(data["ssh"], {"enabled": True, "client_alias": "board",
                                        "login_key": "local/board/login.key", "host_key": "local/board/host.key"})
        self.assertEqual(data["system"]["network"]["nm_network_access"]["config_file"], "local/board/network.yaml")
        conf = resolve(self.recipe)[1]["local_conf_header"]["zz_rf_product"]
        self.assertIn(f'RF_PASSWORD_RECIPE = "/work/{self.recipe.relative_to(product.ROOT)}"', conf)
        self.assertTrue(data["user"]["password"] not in conf)
        self.assertIn('RF_SSH_PASSWORD = "1"', conf)
        self.assertIn('RF_SSH_HOST_MODE = "provisioned"', conf)
        self.assertIn('RF_LOGIN_KEY = "/work/local/board/login.key"', conf)
        self.assertIn('RF_NM_NETWORK_ACCESS_CONFIG = "/work/local/board/network.yaml"', conf)
        for path in (self.client, self.site):
            self.assertEqual(path.stat().st_mode & 0o777, 0o700)
        for path in (self.recipe, self.site / "login.key", self.site / "network.yaml"):
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertEqual({p.name for p in self.site.iterdir()},
                         {"login.key", "login.key.pub", "host.key", "host.key.pub", "network.yaml"})
        config = (self.client / "ssh_config").read_text()
        self.assertIn("StrictHostKeyChecking yes", config)
        self.assertIn(str(self.site / "login.key"), config)
        key = (self.site / "login.key.pub").read_bytes()
        self.invoke(success=False)
        self.assertEqual((self.site / "login.key.pub").read_bytes(), key)

    def test_generated_host_and_group_writable_checkout(self):
        # A fresh checkout may not contain config/recipes at all. An existing
        # one can use a primary-group umask of 002.
        previous = os.umask(0o002)
        try:
            for parent in (self.site.parent, self.recipe.parent):
                parent.mkdir(mode=0o775)
        finally:
            os.umask(previous)
        self.invoke("--user", "operator", "--hostname", "lab-01", "--host-key", "generate")
        data = yaml.safe_load(self.recipe.read_text())
        self.assertEqual(data["ssh"]["host_key"], "local/board/host.key")
        conf = resolve(self.recipe)[1]["local_conf_header"]["zz_rf_product"]
        self.assertIn('RF_HOST_KEY = "/work/local/board/host.key"', conf)
        self.assertIn('RF_USER = "operator"', conf)
        self.assertEqual((self.site / "host.key").stat().st_mode & 0o777, 0o600)
        self.assertEqual((self.client / "known_hosts").read_bytes(),
                         b"board " + init_local.public_key(self.site / "host.key.pub"))
        self.assertEqual((self.client / "host-fingerprint.txt").read_bytes(),
                         init_local.fingerprint(self.site / "host.key.pub"))
        config = (self.client / "ssh_config").read_text()
        for line in ("HostName lab-01.local", "User operator", "StrictHostKeyChecking yes"):
            self.assertIn(line, config)

    def test_external_pair_and_public_login(self):
        key = self.home / "test.key"
        host = init_local.generate(key)
        login = init_local.generate(self.home / "operator")
        self.invoke("--authorized-key", self.home / "operator.pub", "--host-key", key)
        self.assertEqual((self.site / "login.pub").read_bytes(), login)
        self.assertEqual((self.site / "host.key.pub").read_bytes(), host)
        self.assertFalse((self.client / "id_ed25519").exists())

    def test_reject_reused_key_and_unsafe_paths(self):
        self.invoke("--password", success=False)
        self.invoke("--host-key", "first_boot", success=False)
        self.assertFalse(self.site.exists())
        self.invoke("--user", "root", success=False)
        self.invoke("--hostname", "../board", success=False)
        self.invoke(home=self.root, success=False)
        key = self.home / "test.key"
        init_local.generate(key)
        self.invoke("--authorized-key", self.home / "test.key.pub", "--host-key", key, success=False)
        self.assertFalse((self.site / "host.key").exists())
        self.assertFalse(self.recipe.exists())

    def test_interactive_recipe_password(self):
        from argparse import Namespace
        args = Namespace(name="board", hostname=None, user="operator", board=None,
                         product="minimal", password=True, authorized_key=None, host_key="generate")
        with patch.object(sys.stdin, "isatty", return_value=True), \
                patch.object(init_local.getpass, "getpass", side_effect=["one", "two"]):
            with self.assertRaisesRegex(ValueError, "confirmation"):
                init_local.initialize(args, self.root, self.home)
        self.assertFalse(self.site.exists())
        with patch.object(sys.stdin, "isatty", return_value=True), \
                patch.object(init_local.getpass, "getpass", return_value="001234"), \
                patch("builtins.print"):
            init_local.initialize(args, self.root, self.home)
        self.assertEqual(yaml.safe_load(self.recipe.read_text())["user"]["password"], "001234")
        self.assertFalse((self.site / "login.hash").exists())
        self.assertNotIn("001234", str(resolve(self.recipe)))

    def test_dangling_recipe_symlink(self):
        self.recipe.parent.mkdir()
        target = self.home / "unexpected"
        self.recipe.symlink_to(target)
        self.invoke(success=False)
        self.assertFalse(target.exists())
        self.assertFalse(self.client.exists())

    def test_long_recovery_names(self):
        prefix = "x" * 62
        first = init_local.recovery_ssid(prefix + "a")
        self.assertLessEqual(len(first.encode()), 32)
        self.assertNotEqual(first, init_local.recovery_ssid(prefix + "b"))
        self.invoke()
        ap = yaml.safe_load((self.site / "network.yaml").read_text())["ap"]
        self.assertEqual(ap["ssid"], "RoboForge-board")
        self.assertEqual(ap["auth"]["mode"], "wpa-psk")
        self.assertGreaterEqual(len(ap["auth"]["psk"]), 16)
        other = self.root / "other.yaml"
        init_local.recovery_profile(other, "board")
        self.assertNotEqual(ap["auth"], yaml.safe_load(other.read_text())["ap"]["auth"])

    def prepare_deploy(self, mode=None):
        self.output = self.root / "output"
        self.output.mkdir()
        deploy = self.root / "build/tmp/deploy"
        machine = "orangepi-cm5-base"
        images = deploy / "images" / machine
        images.mkdir(parents=True)
        loader = deploy / "isar-deb/ubuntu-noble-arm64/u-boot-rockchip"
        loader.mkdir(parents=True)
        (loader / f"u-boot-{machine}_1_arm64.deb").write_bytes(b"firmware")
        info = dict(machine=machine, image="native", dtb="board.dtb",
                    account="operator", models=True,
                    modules={"sample": {"source": {"github": "org/sample", "branch": "main", "commit": "a"*40}}})
        if mode:
            info["ssh"] = dict(alias="board", hostname="tf-lab", login_mode=mode,
                               host_mode="firstboot" if mode == "build" else "provisioned")
        (images / "roboforge.json").write_text(json.dumps(info))
        for name in ("native.wic", "native.wic.bmap", "native-vmlinuz", "native-initrd.img",
                     "board.dtb", "ignored.log", "native.manifest", "native.wic.manifest",
                     "native.cdx.json", "native.wic.cdx.json", "native.spdx.json", "native.wic.spdx.json"):
            (images / name).write_text(name)
        return images

    def export(self, name, success=True):
        result = subprocess.run([sys.executable, "-B", product.ROOT / "scripts/delivery.py", name],
                                cwd=self.root, capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, success, result.stderr)
        if success:
            out, = self.output.glob(name + "-*")
            self.assertRegex(out.name, rf"^{name}-[0-9]{{8}}-[0-9]{{6}}$")
            return out

    def test_shared_export_and_independent_copy(self):
        images = self.prepare_deploy()
        out = self.export("minimal")
        self.assertEqual({p.name for p in out.iterdir()},
                         {"image.wic", "image.wic.bmap", "delivery.json", "boot", "manifest", "SHA256SUMS"})
        machine, boot, manifest, loader, info = verify.delivery_layout(out / "image.wic", None)
        self.assertEqual(machine, "orangepi-cm5-base")
        self.assertEqual(loader.read_bytes(), b"firmware")
        self.assertEqual(len(list(manifest.iterdir())), 6)
        self.assertEqual((boot / "image-vmlinuz").read_text(), "native-vmlinuz")
        self.assertEqual(info["recipe"], "minimal")
        self.assertEqual(info["modules"], json.loads((images / "roboforge.json").read_text())["modules"])
        (images / "native.wic").write_bytes(b"second build")
        self.assertEqual((out / "image.wic").read_text(), "native.wic")
        subprocess.run(["sha256sum", "--quiet", "-c", "SHA256SUMS"], cwd=out, check=True)
        self.assertFalse(any(p.is_symlink() for p in out.rglob("*")))

    def test_task_scoped_retry_and_stale_receipts(self):
        import hashlib
        images = self.prepare_deploy("build")
        build = self.root / "build"
        meta = images / "roboforge.json"
        info = json.loads(meta.read_text())
        access = build / "tmp/work/test/rf-identity/access"
        access.parent.mkdir(parents=True)
        (build / "access").mkdir()  # existing RC.1 material must be ignored
        self.prepare_keys(access)
        def sha(path):
            return hashlib.sha256(path.read_bytes()).hexdigest()
        info["ssh"].update(access=str(access.relative_to(build)),
                           checksums={n: sha(access / n) for n in ("login.pub", "authorized_keys")})
        info["provenance"] = {"builder": "original"}
        info["bmap_sha256"] = sha(images / "native.wic.bmap")
        meta.write_text(json.dumps(info))
        (images / "native.wic.bmap").write_text("wrong job")
        self.export("minimal", success=False)
        (images / "native.wic.bmap").write_text("native.wic.bmap")
        keys = access / "authorized_keys"
        keys.write_text("partial")
        self.export("minimal", success=False)
        keys.write_bytes((access / "login.pub").read_bytes())
        out = self.export("minimal")
        self.assertEqual((out / "login.pub").read_bytes(), keys.read_bytes())
        self.assertEqual(json.loads((out / "delivery.json").read_text())["provenance"], info["provenance"])
        self.assertNotIn("tmp/work", (out / "delivery.json").read_text())

    def test_incomplete_delivery_is_never_published(self):
        images = self.prepare_deploy()
        (images / "native.wic.bmap").write_bytes(b"")
        self.export("full", success=False)
        self.assertFalse(list(self.output.glob("full-*")))

    def prepare_keys(self, directory, login="", host="", *extra, success=True):
        script = product.ROOT / "layers/meta-roboforge-products/recipes-core/images/files/prepare-ssh"
        result = subprocess.run(["sh", script, directory, login, host, *extra], capture_output=True)
        self.assertEqual(result.returncode == 0, success, result.stderr)

    def test_build_scoped_pairs_and_portable_delivery(self):
        self.prepare_deploy("build")
        access = self.root / "build/access"
        self.prepare_keys(access)
        other = self.root / "second"
        self.prepare_keys(other)
        self.assertNotEqual(init_local.fingerprint(access / "login.pub"), init_local.fingerprint(other / "login.pub"))
        for root in (access, other):
            self.assertFalse((root / "host.key").exists())
        out = self.export("minimal")
        self.assertFalse((out / "host.key").exists())
        self.assertEqual((out / "private").stat().st_mode & 0o777, 0o700)
        self.assertEqual([p.name for p in (out / "private").iterdir()], ["id_ed25519"])
        self.assertIn("ssh -F ./ssh_config board", (out / "LOGIN.txt").read_text())
        self.assertEqual((out / "private/id_ed25519").stat().st_mode & 0o777, 0o600)
        self.assertEqual((out / "login.pub").read_bytes(), (access / "authorized_keys").read_bytes())
        self.assertFalse((out / "host.pub").exists())
        self.assertFalse((out / "known_hosts").exists())
        self.assertNotIn(b"host ", (out / "fingerprints.txt").read_bytes())
        conf = (out / "ssh_config").read_text()
        self.assertNotIn("HostKeyAlias", conf)
        self.assertIn("StrictHostKeyChecking ask", conf)
        self.assertIn("UserKnownHostsFile ~/.ssh/known_hosts", conf)
        self.assertEqual(init_local.run("ssh-keygen", "-y", "-P", "", "-f", out / "private/id_ed25519").split()[:2],
                         init_local.public_key(out / "login.pub").split())
        self.assertIn("IdentityFile ./private/id_ed25519", (out / "ssh_config").read_text())
        subprocess.run(["sha256sum", "--quiet", "-c", "SHA256SUMS"], cwd=out, check=True)

    def test_independent_key_overrides(self):
        self.invoke()
        data = yaml.safe_load(self.recipe.read_text())
        for role in ("login", "host"):
            fixed = self.site / (role + ".key")
            values = {"login": "", "host": ""}
            values[role] = fixed
            recipe = self.recipe.parent / (role + ".yml")
            recipe.write_text(yaml.safe_dump({"extends": data["extends"],
                                               "ssh": {role + "_key": f"local/board/{role}.key"}}))
            header = resolve(recipe)[1]["local_conf_header"]["zz_rf_product"]
            for kind in values:
                mode = "provisioned" if kind == role else ("build" if kind == "login" else "firstboot")
                self.assertIn(f'RF_SSH_{kind.upper()}_MODE = "{mode}"', header)
            for i in (1, 2):
                self.prepare_keys(self.root / f"{role}-{i}", **values)
            for kind, pub in (("login", "login.pub"), ("host", "host.key.pub")):
                if kind == "host" and kind != role:
                    self.assertFalse((self.root / f"{role}-1" / pub).exists())
                    continue
                ids = {init_local.fingerprint(self.root / f"{role}-{i}" / pub) for i in (1, 2)}
                if kind == role:
                    self.assertEqual(ids, {init_local.fingerprint(self.site / (kind + ".key.pub"))})
                else:
                    self.assertEqual(len(ids), 2)

    def test_export_rejects_unrelated_login_pair(self):
        self.prepare_deploy("build")
        access = self.root / "build/access"
        self.prepare_keys(access)
        (access / "login.pub").write_bytes(init_local.generate(self.home / "unrelated"))
        self.export("minimal", success=False)
        self.assertFalse(list(self.output.glob("minimal-*")))

    def test_fixed_pair_validation_and_extra_keys(self):
        self.invoke()
        login, host = self.site / "login.key", self.site / "host.key"
        self.prepare_keys(self.root / "reused", login, login, success=False)
        self.prepare_keys(self.root / "mixed", login, host, self.site / "host.key.pub", success=False)
        extra = init_local.generate(self.home / "extra")
        self.prepare_keys(self.root / "valid", login, host, self.home / "extra.pub")
        self.assertEqual((self.root / "valid/authorized_keys").read_bytes(),
                         init_local.public_key(self.site / "login.key.pub") + extra)
        (self.site / "login.key.pub").write_bytes(extra)
        self.prepare_keys(self.root / "mismatch", login, host, success=False)

    def bundle(self, external=False):
        self.prepare_deploy("external" if external else "provisioned")
        login = self.site / ("login.pub" if external else "login.key.pub")
        private = "" if external else self.site / "login.key"
        self.prepare_keys(self.root / "build/access", private, self.site / "host.key", login)
        out = self.export("local-board")
        self.assertEqual((out / "login.pub").read_bytes(), init_local.public_key(login))
        self.assertEqual((out / "private/id_ed25519").exists(), not external)
        self.assertEqual((out / "known_hosts").read_bytes(), (self.client / "known_hosts").read_bytes())
        for name in ("login", "host"):
            fingerprint = self.client / (name + "-fingerprint.txt")
            if fingerprint.exists():
                self.assertIn(fingerprint.read_bytes(), (out / "fingerprints.txt").read_bytes())
        self.assertNotIn("/work/local", (out / "delivery.json").read_text())
        self.assertEqual(out.stat().st_mode & 0o777, 0o700)
        self.assertTrue(all(p.stat().st_mode & 0o777 == 0o600 for p in out.rglob("*") if p.is_file()))
        self.assertFalse(any(p.name in {"host.key", "network.yaml"} for p in out.rglob("*")))
        check = ["sha256sum", "--quiet", "-c", "SHA256SUMS"]
        subprocess.run(check, cwd=out, check=True)
        (out / "image.wic").write_bytes(b"changed")
        self.assertNotEqual(subprocess.run(check, cwd=out, capture_output=True).returncode, 0)
        return subprocess.check_output(["ssh", "-G", "-F", "./ssh_config", "board"], cwd=out,
                                       stderr=subprocess.PIPE, text=True)

    def test_external_key_firstboot_password_disabled(self):
        pub = self.home / "operator"
        init_local.generate(pub)
        images = self.prepare_deploy("external")
        meta = images / "roboforge.json"
        info = json.loads(meta.read_text())
        info["ssh"]["host_mode"] = "firstboot"
        info["ssh_password"] = False
        meta.write_text(json.dumps(info))
        self.prepare_keys(self.root / "build/access", "", "", self.home / "operator.pub")
        out = self.export("local-board")
        self.assertFalse((out / "private").exists())
        self.assertIn("PasswordAuthentication no", (out / "ssh_config").read_text())
        self.assertNotIn("before password", (out / "LOGIN.txt").read_text())

    def test_retired_shared_parent(self):
        self.invoke(product_name="custom", success=False)
        self.assertFalse(self.recipe.exists())
        self.assertFalse(self.client.exists())

    def test_renamed_development_recipe(self):
        shutil.copyfile(product.ROOT / "config/products/full.yml", self.root / "config/products/lab.yml")
        self.invoke("--board", "RK3588s-opiCM5-base", product_name="lab")
        self.assertFalse(yaml.safe_load(self.recipe.read_text())["features"]["docker"]["user_access"])

    def test_wrong_native_board_rejected(self):
        images = self.prepare_deploy()
        job = self.root / "build/product.yml"
        job.write_text(yaml.safe_dump({"local_conf_header": {"zz_rf_product":
                       'RF_PRODUCT_BOARD = "RK3576-yr7635"'}}))
        self.export("full", success=False)
        meta = images / "roboforge.json"
        info = json.loads(meta.read_text())
        info["board"] = "RK3576-yr7635"
        meta.write_text(json.dumps(info))
        self.export("full", success=False)
        self.assertFalse(list(self.output.iterdir()))

    def test_local_yr7635_full(self):
        path = "config/products/full-yr7635.yml"
        shutil.copyfile(product.ROOT / path, self.root / path)
        self.invoke(product_name="full-yr7635")
        base, meta = resolve(self.recipe)
        self.assertEqual(base, "kas/yr7635.yml")
        self.assertIn('RF_FEATURE_DOCKER_USER_ACCESS = "0"', meta["local_conf_header"]["zz_rf_product"])

    def test_full_board_override_yr7635(self):
        path = "config/products/full.yml"
        shutil.copyfile(product.ROOT / path, self.root / path)
        self.invoke("--board", "yr7635-main-v20", product_name="full")
        self.assertEqual(yaml.safe_load(self.recipe.read_text())["extends"], ["../products/full.yml"])
        base, meta = resolve(self.recipe)
        self.assertEqual(base, "kas/yr7635.yml")
        self.assertIn('RF_FEATURE_DOCKER_USER_ACCESS = "0"', meta["local_conf_header"]["zz_rf_product"])

    def test_local_stable_identity_and_delivery(self):
        board = "orangepi-cm5-minicore-v2"
        shutil.copyfile(product.ROOT / "config/products/full.yml", self.root / "config/products/full.yml")
        self.invoke("--board", "../invalid", product_name="full", success=False)
        self.assertFalse(self.client.exists())
        if not (self.root / f"config/boards/{board}.yml").exists():
            board = "orangepi-cm5-base"
        self.invoke("--board", board, "--hostname", "tf-lab", "--user", "operator",
                    "--host-key", "generate", product_name="full")
        data = yaml.safe_load(self.recipe.read_text())
        self.assertEqual(data["board"], board)
        self.assertFalse(data["features"]["docker"]["user_access"])
        self.assertEqual(data["extends"], ["../products/full.yml"])
        self.assertEqual(data["ssh"]["host_key"], "local/board/host.key")
        base, meta = resolve(self.recipe)
        self.assertEqual(base, "kas/minicore.yml" if board.endswith("minicore-v2") else "kas/cm5.yml")
        header = meta["local_conf_header"]["zz_rf_product"]
        for entry in ('RF_SSH_HOST_MODE = "provisioned"', 'RF_SSH_CLIENT_ALIAS = "board"',
                      'RF_USER = "operator"', 'RF_HOSTNAME = "tf-lab"', "rkrobot-yolo", "rkrobot-llm"):
            self.assertIn(entry, header)
        before = [(self.site / name).read_bytes() for name in ("login.key.pub", "host.key.pub")]
        self.invoke(product_name="full", success=False)
        conf = self.bundle()
        self.assertIn("identityfile ./private/id_ed25519", conf)
        self.assertIn("stricthostkeychecking true", conf)
        self.assertIn("user operator", conf)
        self.assertIn("preferredauthentications publickey,password", conf)
        self.assertIn("hostname tf-lab.local", conf)
        self.assertIn("hostkeyalias board", conf)
        self.assertIn("userknownhostsfile ./known_hosts", conf)
        self.assertEqual(before, [(self.site / name).read_bytes() for name in ("login.key.pub", "host.key.pub")])

    def test_external_login_and_fixed_host_bundle(self):
        init_local.generate(self.home / "external")
        self.invoke("--authorized-key", self.home / "external.pub")
        conf = self.bundle(external=True)
        self.assertIn("stricthostkeychecking true", conf)
        self.assertIn("identityfile ./login.pub", conf)
        self.assertFalse((self.client / "id_ed25519").exists())
