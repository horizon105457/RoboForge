# SPDX-License-Identifier: GPL-3.0-or-later
"""Export one completed Wic from a fresh Isar work tree, under the build lock."""

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import yaml

from boards import PUBLIC, board_key
from init_local import fingerprint, public_key, run, ssh_config


def digest(path):
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(chunk)
    return sha.hexdigest()


def client_files(out, access, ssh, user, password):
    if access.is_symlink() or access.stat().st_mode & 0o777 != 0o700:
        raise ValueError("expected a private access directory")
    if ssh["host_mode"] not in ("provisioned", "firstboot", "build") or ssh["login_mode"] not in (
            "provisioned", "build", "external"):
        raise ValueError("unknown identity mode")
    if "access" in ssh:
        files = {"login.pub", "authorized_keys"}
        if ssh["host_mode"] == "provisioned":
            files.add("host.key.pub")
        checks = ssh["checksums"]
        if files != checks.keys() or any((access / name).is_symlink() or
                                         digest(access / name) != checks[name] for name in files):
            raise ValueError("identity changed since native deployment")
    alias = ssh["alias"]
    login, host = access / "login.pub", access / "host.key.pub"
    login_key = public_key(login)
    firstboot = ssh["host_mode"] == "firstboot"
    known = None if firstboot else "./known_hosts"
    fingerprints = b"login " + fingerprint(login)
    if firstboot:
        if host.exists() or (access / "host.key").exists():
            raise ValueError("unexpected host identity")
        trust = "Check the first fingerprint on the console. Trust is saved by destination in ~/.ssh/known_hosts."
    else:
        host_key = public_key(host)
        if host_key == login_key or not host_key.startswith(b"ssh-ed25519 "):
            raise ValueError("expected a distinct Ed25519 host public key")
        (out / "host.pub").write_bytes(host_key)
        (out / "known_hosts").write_bytes(alias.encode() + b" " + host_key)
        fingerprints += b"host " + fingerprint(host)
        trust = "The client checks the registered host key in ./known_hosts."
    external = ssh["login_mode"] == "external"
    if external:
        identity = f"~/.roboforge/{alias}/id_ed25519"
        note = "Use your registered key with -i /path/to/key or an SSH agent."
    else:
        identity = "./private/id_ed25519"
        note = "Keep private/id_ed25519 private and preserve its mode 0600."
        private = out / identity
        private.parent.mkdir(mode=0o700)
        copy(access / "login.key", private)
        if (private.stat().st_mode & 0o777 != 0o600 or
                run("ssh-keygen", "-y", "-P", "", "-f", private).split()[:2] != login_key.split()):
            raise ValueError("delivery login key pair does not match")
    config = ssh_config(alias, ssh["hostname"], user, known, identity, password)
    if external:
        config += "    IdentityFile ./login.pub\n"
    (out / "ssh_config").write_text(config)
    (out / "LOGIN.txt").write_text(
        f"From this directory, connect to {user}@{ssh['hostname']}.local with\n"
        f"  ssh -F ./ssh_config {alias}\n"
        f"To use an IP address, add -o HostName=<IP> before {alias}.\n"
        f"{note}\n"
        f"{trust}\n"
        f"Authentication: {'public key or password' if password else 'public key only'}.\n"
        "Verify unexpected host key changes on the device console.\n"
        "Before deployment, replace the initial password, revoke debug access "
        "and assign a unique host key to each device.\n")
    (out / "login.pub").write_bytes(login_key)
    (out / "fingerprints.txt").write_bytes(fingerprints)


def copy(source, target):
    if source.is_symlink() or not source.is_file() or not source.stat().st_size:
        raise ValueError(f"missing or invalid artifact: {source.name}")
    subprocess.run(["cp", "--reflink=auto", "--sparse=always", "--", source, target], check=True)


def publish(product, deploy, output):
    images = list(deploy.glob("images/*/*.wic"))
    job = deploy.parents[1] / "product.yml"
    if job.is_symlink():
        raise ValueError("unsafe job configuration")
    header = yaml.safe_load(job.read_text())["local_conf_header"]["zz_rf_product"].splitlines() if job.exists() else []
    if 'IMAGE_FSTYPES = "tar"' in header:
        if images:
            raise ValueError("unexpected Wic for non-disk job")
        return None
    if len(images) != 1:
        raise ValueError("expected exactly one completed Wic")
    image = images[0]
    info = json.loads((image.parent / "roboforge.json").read_text())
    machine = image.parent.name
    if header and f'RF_PRODUCT_BOARD = "{info.get("board")}"' not in header:
        raise ValueError("job and native board disagree")
    if info.get("board") in PUBLIC.values() and board_key(info["board"]) != machine:
        raise ValueError("board and native machine disagree")
    if info["machine"] != machine or info["image"] != image.stem:
        raise ValueError("image and native metadata disagree")
    if "bmap_sha256" in info and digest(image.with_suffix(".wic.bmap")) != info["bmap_sha256"]:
        raise ValueError("stale native metadata for this disk")
    dtb = info["dtb"]
    if not dtb.endswith(".dtb") or Path(dtb).name != dtb:
        raise ValueError("expected one board DTB")
    loaders = list(deploy.glob(f"isar-deb/*/u-boot-rockchip/u-boot-{machine}_*.deb"))
    if len(loaders) != 1:
        raise ValueError("expected one matching U-Boot package")

    now = datetime.now(timezone.utc)
    dest = output / (product + now.strftime("-%Y%m%d-%H%M%S"))
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(dest)
    # Publish by same-filesystem rename. An interrupted export stays hidden.
    out = Path(tempfile.mkdtemp(prefix=".partial-", dir=output))
    boot, manifest = out / "boot", out / "manifest"
    boot.mkdir()
    manifest.mkdir()
    copy(image, out / "image.wic")
    copy(image.with_suffix(".wic.bmap"), out / "image.wic.bmap")
    for stem in ("", ".wic"):
        for ext in (".manifest", ".cdx.json", ".spdx.json"):
            suffix = stem + ext
            copy(image.with_name(image.stem + suffix), manifest / ("image" + suffix))
    for suffix in ("-vmlinuz", "-initrd.img"):
        copy(image.with_name(image.stem + suffix), boot / ("image" + suffix))
    copy(image.with_name(dtb), boot / dtb)
    copy(loaders[0], boot / loaders[0].name)

    ssh = info.pop("ssh", None)
    if ssh:
        if "bmap_sha256" in info and "access" not in ssh:
            raise ValueError("missing rootfs task directory")
        build = deploy.parents[1]
        access = build / ssh.get("access", "access")  # RC.1 used build/access.
        if "access" in ssh and (not access.resolve().is_relative_to((build / "tmp/work").resolve())
                                or access.parts[-2:] != ("rf-identity", "access")):
            raise ValueError("invalid rootfs task directory")
        client_files(out, access, ssh, info["account"], info.get("ssh_password", True))
        info.update(ssh_alias=ssh["alias"], ssh_login_mode=ssh["login_mode"],
                    ssh_host_mode=ssh["host_mode"])
    info.update(recipe=product, created=now.isoformat(timespec="seconds"), image="image.wic",
                sha256=digest(out / "image.wic"))
    (out / "delivery.json").write_text(json.dumps(info, indent=2) + "\n")
    with (out / "SHA256SUMS").open("x") as sums:
        for path in sorted(out.rglob("*")):
            if path.is_file() and path.name != "SHA256SUMS":
                checksum = info["sha256"] if path.name == "image.wic" else digest(path)
                sums.write(f"{checksum}  {path.relative_to(out)}\n")
    out.rename(dest)
    return dest


if __name__ == "__main__":
    os.umask(0o077)
    path = publish(sys.argv[1], Path("build/tmp/deploy"), Path("output"))
    if path:
        print("Delivery:", path)
