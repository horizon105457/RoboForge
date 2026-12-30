# SPDX-License-Identifier: GPL-3.0-or-later
"""Create a private machine overlay and a separate OpenSSH client directory."""

import argparse
import getpass
import hashlib
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys

import yaml


class Parser(argparse.ArgumentParser):
    def error(self, message):
        # Never echo a misplaced credential from the command line.
        super().error("invalid arguments; see --help. --password takes no value")


def run(*args):
    return subprocess.run(args, check=True, stdin=subprocess.DEVNULL,
                          capture_output=True).stdout


def public_key(path):
    if path.suffix != ".pub" or path.is_symlink() or not path.is_file():
        raise ValueError("expected a regular .pub file")
    lines = path.read_bytes().splitlines()
    if len(lines) != 1 or not re.fullmatch(rb"ssh-(ed25519|rsa) [A-Za-z0-9+/]+=*( .*)?", lines[0]):
        raise ValueError("expected one OpenSSH Ed25519 or RSA public key")
    return b" ".join(lines[0].split()[:2]) + b"\n"


def publish(path, data):
    with path.open("xb") as stream:
        stream.write(data)


def generate(path):
    run("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "roboforge", "-f", path)
    return public_key(Path(str(path) + ".pub"))


def fingerprint(path):
    return run("ssh-keygen", "-E", "sha256", "-lf", path).split()[1] + b"\n"


def import_host(source, target, login_id):
    source = Path(source)
    if (source.suffix != ".key" or source.is_symlink() or not source.is_file()
            or source.stat().st_uid != os.getuid() or source.stat().st_mode & 0o077):
        raise ValueError("use an owner-only, dedicated Ed25519 .key and matching .key.pub")
    public = public_key(source.with_suffix(".key.pub"))
    if not public.startswith(b"ssh-ed25519 "):
        raise ValueError("expected an Ed25519 host key")
    if fingerprint(source.with_suffix(".key.pub")) == login_id:
        raise ValueError("host and login keys must be different")
    derived = run("ssh-keygen", "-y", "-P", "", "-f", source)
    if derived.split()[:2] != public.split():
        raise ValueError("host key pair does not match")
    with target.open("xb") as stream:
        subprocess.run(["cat", "--", source], stdout=stream, check=True)
    publish(target.with_suffix(".key.pub"), public)
    return public


def recovery_ssid(name):
    ssid = "RoboForge-" + name
    if len(ssid) > 32:
        ssid = ssid[:19] + "-" + hashlib.sha256(name.encode()).hexdigest()[:12]
    return ssid


def recovery_profile(path, name):
    template = Path(__file__).resolve().parents[1] / "config/network/recovery.yaml"
    profile = yaml.safe_load(template.read_text())
    profile["ap"]["ssid"] = recovery_ssid(name)
    profile["ap"]["auth"]["psk"] = secrets.token_urlsafe(18)
    publish(path, yaml.safe_dump(profile, sort_keys=False).encode())


def ssh_config(name, hostname, user, known_hosts, identity, password=True):
    trust = (f"    HostKeyAlias {name}\n    UserKnownHostsFile {known_hosts}\n    StrictHostKeyChecking yes\n"
             if known_hosts else "    UserKnownHostsFile ~/.ssh/known_hosts\n    StrictHostKeyChecking ask\n")
    return (
        f"Host {name}\n"
        f"    HostName {hostname}.local\n"
        f"    User {user}\n"
        f"{trust}"
        "    GlobalKnownHostsFile /dev/null\n"
        "    HostKeyAlgorithms ssh-ed25519\n"
        f"    PreferredAuthentications publickey{',password' if password else ''}\n"
        f"    PasswordAuthentication {'yes' if password else 'no'}\n"
        "    KbdInteractiveAuthentication no\n"
        "    IdentitiesOnly yes\n"
        f"    IdentityFile {identity}\n"
    )


def initialize(args, root, home):
    name, user = args.name, args.user
    hostname = name if args.hostname is None else args.hostname
    if not all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", s) for s in (name, hostname)):
        raise ValueError("invalid name or hostname")
    if user == "root" or not re.fullmatch(r"[a-z][a-z0-9_]{0,30}", user):
        raise ValueError("invalid non-root username")
    if args.host_key != "generate" and not args.host_key.endswith(".key"):
        raise ValueError("--host-key expects generate or a dedicated .key file")
    if args.password and not sys.stdin.isatty():
        raise ValueError("--password requires an interactive terminal")
    if args.password:
        password = getpass.getpass("Initial password (stored in the local recipe): ")
        if not password or password != getpass.getpass("Confirm password: "):
            raise ValueError("password is empty or confirmation differs")
    else:
        # A new private recipe must not inherit the public development password.
        password = secrets.token_urlsafe(18)

    if args.board is not None:
        if (not re.fullmatch(r"[a-z0-9][a-z0-9-]*", args.board)
                or not (root / "config/boards" / (args.board + ".yml")).is_file()):
            raise ValueError("unknown board")
        if args.product == "full-yr7635" and args.board != "yr7635-main-v20":
            raise ValueError("full-yr7635 selects yr7635-main-v20")
        if args.product == "full" and args.board == "yr7635-main-v20":
            raise ValueError("use full-yr7635 for this board")
    product = root / "config/products" / (args.product + ".yml")
    recipe = root / f"config/recipes/local-{name}.yml"
    site = root / "local" / name
    client = home / ".roboforge" / name
    if not product.is_file() or product.is_symlink():
        raise ValueError("missing product")
    if client.resolve().is_relative_to(root.resolve()):
        raise ValueError("client configuration must stay outside the workspace")
    for path in (root / "config", recipe.parent, site.parent, client.parent):
        if path.is_symlink():
            raise ValueError("refusing symlinked configuration directory")
    if any(p.exists() or p.is_symlink() for p in (recipe, site, client)):
        raise ValueError("local identity already exists; choose a different name")
    for parent in (recipe.parent, site.parent, client.parent):
        parent.mkdir(mode=0o700, exist_ok=True)
        stat = parent.stat()
        # A trusted checkout can have group-writable source directories.
        project_group = parent != client.parent and stat.st_gid == os.getgid()
        if stat.st_uid != os.getuid() or stat.st_mode & (0o002 if project_group else 0o022):
            raise ValueError("identity directory must be owner-controlled")
    for path in (site, client):
        path.mkdir(mode=0o700)

    ssh = {"enabled": True, "client_alias": name, "host_key": f"local/{name}/host.key"}
    account = {"name": user, "password": password, "sudo": "password"}
    if args.authorized_key:
        login = public_key(args.authorized_key)
        publish(site / "login.pub", login)
        publish(client / "login.pub", login)
        ssh["authorized_keys"] = [f"local/{name}/login.pub"]
        identity = f"~/.roboforge/{name}/login.pub"
        login_id = fingerprint(site / "login.pub")
    else:
        generate(site / "login.key")
        ssh["login_key"] = f"local/{name}/login.key"
        identity = '"' + str(site / "login.key").replace("%", "%%").replace('"', r'\"') + '"'
        login_id = fingerprint(site / "login.key.pub")
    publish(client / "login-fingerprint.txt", login_id)
    target = site / "host.key"
    host = generate(target) if args.host_key == "generate" else import_host(args.host_key, target, login_id)
    host_id = fingerprint(site / "host.key.pub")
    if host_id == login_id:
        raise ValueError("host and login keys must be different")
    publish(client / "host-fingerprint.txt", host_id)
    publish(client / "known_hosts", name.encode() + b" " + host)
    config = ssh_config(name, hostname, user, f"~/.roboforge/{name}/known_hosts", identity)
    publish(client / "ssh_config", config.encode())
    recovery_profile(site / "network.yaml", name)
    system = {"hostname": hostname, "network": {"nm_network_access": {
        "config_file": f"local/{name}/network.yaml"}}}
    overlay = {"extends": [f"../products/{product.name}"], "system": system,
               "user": account, "ssh": ssh}
    if args.product in ("full", "full-yr7635"):
        overlay["features"] = {"docker": {"user_access": False}}
    if args.board:
        overlay["board"] = args.board
    publish(recipe, yaml.safe_dump(overlay, sort_keys=False).encode())
    print(f"Created {recipe.relative_to(root)} and ~/.roboforge/{name}/ssh_config")
    print(f"Prepare module inputs: ./build.sh prepare local-{name}")


def main():
    parser = Parser(prog="./build.sh init-local", description=__doc__, allow_abbrev=False)
    parser.add_argument("product", choices=("minimal", "full", "full-yr7635"))
    parser.add_argument("name")
    parser.add_argument("--board", help="select a registered BSP for this device")
    parser.add_argument("--hostname")
    parser.add_argument("--user", default="robot")
    parser.add_argument("--authorized-key", type=Path, metavar="LOGIN.pub")
    parser.add_argument("--host-key", default="generate", metavar="generate|HOST.key",
                        help="default: generate and retain a dedicated host identity")
    parser.add_argument("--password", action="store_true", help="prompt instead of generating a local recipe password")
    args = parser.parse_args()
    os.umask(0o077)
    try:
        initialize(args, Path(__file__).resolve().parents[1], Path.home())
    except (OSError, subprocess.CalledProcessError, ValueError) as exc:
        detail = str(exc) if isinstance(exc, ValueError) else "check inputs, permissions and required tools"
        sys.exit("init-local: " + detail)


if __name__ == "__main__":
    main()
