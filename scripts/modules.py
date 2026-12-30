# SPDX-License-Identifier: GPL-3.0-or-later
"""Resolve managed inputs in one bounded native session per phase."""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

from scripts import product

DOWNLOADS = Path("cache/downloads")
ARCHES = ("arm64", "all")
VERSION = r"[0-9]+\.[0-9]+\.[0-9]+"
SHA = r"[0-9a-f]{40}"


def require(value, pattern, label):
    if not isinstance(value, str) or not re.fullmatch(pattern, value):
        raise ValueError(f"invalid {label}")


def enabled(spec, default):
    value = spec.get("enabled", default)
    if not isinstance(value, bool):
        raise ValueError("enabled must be boolean")
    return value


def select(data):
    controlled = product.controlled_modules(data)
    modules = data["modules"]
    if not isinstance(modules, dict):
        raise ValueError("expected modules mapping")
    for package, active in controlled.items():
        if active and package not in modules:
            raise ValueError(f"missing {package} registration")
    selected = {}
    for name, spec in modules.items():
        product.name(name)
        allowed = ("github", "enabled", "install", "deb", "source", "inputs", "license", "machine", "site", "private")
        if "site" in spec:
            allowed += ("config_file",)
        product.fields(spec, allowed, name)
        require(spec.get("github"), r"[A-Za-z0-9-]+/[A-Za-z0-9_-][A-Za-z0-9_.-]*", f"{name}.github")
        if not isinstance(spec.get("private", False), bool):
            raise ValueError(f"{name}: private must be boolean")
        active = enabled(spec, False)
        if name in controlled:
            if "enabled" in spec:
                raise ValueError(f"{name} is controlled by system.network")
            active = controlled[name]
        install = spec.get("install")
        if install is None:
            install = [name]
        product.packages(install)
        item = {"github": spec["github"], "install": install}
        if spec.get("private"):
            item["private"] = True
        if "license" in spec:
            require(spec["license"], r"[A-Za-z0-9.+-]+(?: & [A-Za-z0-9.+-]+)*", "license")
            item["license"] = spec["license"]
        if "machine" in spec:
            machines = spec["machine"]
            if isinstance(machines, str):
                machines = [machines]
            if not isinstance(machines, list) or not machines:
                raise ValueError(f"{name}: expected a machine or non-empty list")
            for machine in machines:
                require(machine, r"[a-z0-9][a-z0-9-]*", "machine")
            item["machine"] = list(dict.fromkeys(machines))
        if "deb" in spec:
            deb = spec["deb"]
            product.fields(deb, ("enabled", "version", "sha256", "depends"), name)
            product.packages(deb.get("depends", []))
            if "sha256" in deb:
                require(deb["sha256"], r"[0-9a-f]{64}", f"{name}.sha256")
            if deb.get("version") is not None:
                require(deb["version"], VERSION, f"{name}.version")
            if enabled(deb, True):
                item["deb"] = deb
        if "source" in spec:
            src = spec["source"]
            product.fields(src, ("enabled", "branch", "commit", "build", "ros2", "architecture", "depends", "provides"), name)
            for field in ("depends", "provides"):
                product.packages(src.get(field, []))
                if field in src and src.get("build") == "recipe":
                    raise ValueError(f"{name}: declare {field} in the native recipe")
            branch = src.get("branch")
            require(branch, r"[A-Za-z0-9_./+-]+", f"{name}.branch")
            if branch.startswith("-") or subprocess.run(
                    ["git", "check-ref-format", "refs/heads/" + branch]).returncode:
                raise ValueError(f"invalid branch for {name}")
            if src.get("commit") is not None:
                require(src["commit"], SHA, f"{name}.commit")
            build = src.get("build")
            if build not in ("debian", "ros2", "recipe"):
                raise ValueError(f"invalid source build for {name}")
            if src.get("architecture", "any") not in ("any", "all"):
                raise ValueError(f"invalid architecture for {name}")
            if ("ros2" in src and build != "ros2") or (build == "ros2" and src.get("architecture") == "all"):
                raise ValueError(f"invalid ROS 2 configuration for {name}")
            ros = src.get("ros2", {})
            product.fields(ros, ("build_depends", "depends", "recipes"), name)
            for deps in ros.values():
                product.packages(deps)
            if enabled(src, True):
                item["source"] = src
        if active:
            if "deb" in item and install not in ([], [name]):
                raise ValueError(f"{name}: a release can only install its own package")
            if "deb" not in item and "source" not in item:
                raise ValueError(f"{name}: no enabled channel")
            selected[name] = item
    for package, active in controlled.items():
        if not active and any(package in item["install"] for item in selected.values()):
            raise ValueError(f"{package} requires its network feature")
    return selected


def installation(selected, board):
    extras = board.get("module_extras", {})
    packages = []
    for spec in selected.values():
        for package in spec["install"]:
            packages.append(package)
            packages.extend(extras.get(package, []))
    return product.packages(packages).split()


def validate(selected, pins):
    if not isinstance(pins, dict) or pins.keys() != selected.keys():
        raise ValueError("inputs must cover exactly the enabled modules")
    for name, spec in selected.items():
        entry = pins[name]
        product.fields(entry, ("source", "deb"), name)
        if len(entry) != 1:
            raise ValueError(f"{name}: expected one selected channel")
        channel, pin = next(iter(entry.items()))
        if channel not in spec or not isinstance(pin, dict) or pin.get("github") != spec["github"]:
            raise ValueError(f"{name}: incompatible channel or repository")
        requirement = spec[channel]
        if channel == "source":
            product.fields(pin, ("github", "branch", "commit"), name)
            if pin.get("branch") != requirement["branch"]:
                raise ValueError(f"{name}: branch mismatch")
            key, pattern = "commit", SHA
        else:
            if spec["install"] not in ([], [name]):
                raise ValueError(f"{name}: a release can only install its own package")
            product.fields(pin, ("github", "version", "architecture", "sha256"), name)
            if pin.get("architecture") not in ARCHES:
                raise ValueError(f"{name}: incompatible deb architecture")
            require(pin.get("sha256"), r"[0-9a-f]{64}", f"{name}.sha256")
            if requirement.get("sha256") not in (None, pin["sha256"]):
                raise ValueError(f"{name}: pinned SHA-256 mismatch")
            key, pattern = "version", VERSION
        require(pin.get(key), pattern, f"{name}.{key}")
        if requirement.get(key) not in (None, pin[key]):
            raise ValueError(f"{name}: {key} mismatch")


def requirements(path):
    if path.suffix != ".yml" or path.name.endswith(".lock.yml") or path.is_symlink():
        raise ValueError("expected a product YAML file")
    return product.merge(product.read(product.ROOT / "config/default.yml"), product.read(path))


def session(selected, mode):
    if not selected:
        return {}
    if mode not in ("local", "remote", "check"):
        raise ValueError("unexpected module action")
    # Send only validated module fields, never the product or its site settings.
    request = json.dumps({"mode": mode, "modules": selected})
    output = subprocess.check_output(
        ["bash", "-c", 'rf_module_session "$1" "$2"', "modules", mode,
         "private" if any(spec.get("private") for spec in selected.values()) else "public"],
        input=request, text=True)
    pins = json.loads(output)
    if not isinstance(pins, dict) or not pins.keys() <= selected.keys():
        raise ValueError("unexpected managed module result")
    validate({k: selected[k] for k in pins} if mode == "local" else selected, pins)
    return pins


def inputs(selected, action="local"):
    pins = session(selected, "local")
    missing = {name: spec for name, spec in selected.items() if name not in pins}
    if missing and action != "prepare":
        raise ValueError(f"{', '.join(missing)}: no suitable input, run prepare or check the requested version")
    if missing:
        pins = {**pins, **session(missing, "remote")}
    return pins


def filename(name, pin):
    return f"{name}_{pin['version']}_{pin['architecture']}.deb"


def github(path):
    from scripts.native_fetch import CURL_RETRY
    # curl can rewind a file on retry, but not a stdout pipe. Never follow
    # metadata redirects or include the upstream response body in errors.
    with tempfile.NamedTemporaryFile(dir="/run/rf") as body:
        status = subprocess.check_output([
            "curl", "-q", "--config", "/run/rf/api", "--silent", *CURL_RETRY,
            "--max-time", "60", "--output", body.name, "--write-out", "%{http_code}",
            "https://api.github.com/repos/" + path], text=True)
        if status == "404":
            return None
        if status != "200":
            raise ValueError(f"GitHub release lookup failed (HTTP {status})")
        return json.load(body)


def release(name, spec):
    version = spec["deb"].get("version")
    endpoint = f"tags/v{version}" if version else "latest"
    repo = spec["github"]
    base = f"{repo}/releases"
    data = github(f"{base}/{endpoint}")
    if data is None:
        # A private repository can return 404 on access denial.
        if not isinstance(github(base + "?per_page=1"), list):
            raise ValueError(f"{name}: cannot confirm release access")
        return None
    tag = data["tag_name"]
    if (version and tag != "v" + version) or data["draft"] or data["prerelease"] or not re.fullmatch("v" + VERSION, tag):
        raise ValueError(f"{name}: expected a stable vX.Y.Z release")
    for arch in ARCHES:
        pin = dict(github=repo, version=tag[1:], architecture=arch)
        assets = [a for a in data["assets"] if a["name"] == filename(name, pin)]
        if not assets:
            continue
        asset, = assets
        digest = asset.get("digest") or ""
        if asset["state"] != "uploaded" or not re.fullmatch("sha256:[a-f0-9]{64}", digest):
            raise ValueError(f"{name}: expected a complete GitHub asset with SHA-256")
        if type(asset["id"]) is not int or asset["id"] <= 0:
            raise ValueError(f"{name}: invalid asset id")
        return dict(pin, sha256=digest[7:]), f"https://api.github.com/repos/{base}/assets/{asset['id']}"
    return None


def verify(path, name, pin):
    if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != pin["sha256"]:
        raise ValueError(f"{name}: SHA-256 mismatch in {path}")
    verify_identity(path, name, pin)


def verify_identity(path, name, pin):
    meta = subprocess.check_output(["dpkg-deb", "--show",
        "--showformat=${Package} ${Version} ${Architecture}", path], text=True)
    if meta != f"{name} {pin['version']} {pin['architecture']}":
        raise ValueError(f"{name}: unexpected deb metadata")


def cached_release(name, spec, fetcher=None):
    # Component tests can also verify a trusted external package without BitBake.
    downloads = fetcher.downloads if fetcher else DOWNLOADS
    choices = []
    version = spec["deb"].get("version")
    for record in downloads.glob(f"{name}_*.deb.json"):
        if record.is_symlink():
            raise ValueError(f"unsafe release metadata: {record}")
        pin = json.loads(record.read_text())
        if pin["github"] != spec["github"] or (version and version != pin["version"]):
            continue
        validate({name: spec}, {name: {"deb": pin}})
        path = record.with_suffix("")
        if filename(name, pin) != path.name:
            raise ValueError(f"unexpected release metadata: {record}")
        if path.exists() or path.is_symlink():
            choices.append(pin)
    if not choices:
        return None

    def rank(pin):
        return tuple(map(int, pin["version"].split("."))), -ARCHES.index(pin["architecture"])

    pin = max(choices, key=rank)
    if fetcher:
        fetcher.verify_deb(downloads / filename(name, pin), name, pin)
    return pin


def check_tree(git, commit):
    # Git LFS and gitlinks require additional remote inputs outside this contract.
    tree = subprocess.check_output(git + ["ls-tree", "-r", commit])
    if any(line.startswith(b"160000 ") for line in tree.splitlines()):
        raise ValueError("managed Git submodules are unsupported")
    lfs = subprocess.run(git + ["grep", "-q", "filter=lfs", commit, "--", ".gitattributes", "*/.gitattributes"])
    if lfs.returncode != 1:
        raise ValueError("unsupported Git LFS attributes or unreadable tree")


def validate_source(git, head, commit):
    check_tree(git, head)
    if commit and commit != head:
        subprocess.run(git + ["merge-base", "--is-ancestor", commit, head], check=True)
        check_tree(git, commit)


def choose(name, spec, mode, fetcher):
    if "deb" in spec:
        if mode == "local":
            pin = cached_release(name, spec, fetcher)
            if pin:
                return {"deb": pin}
        else:
            asset = release(name, spec)
            if asset:
                pin, url = asset
                validate({name: spec}, {name: {"deb": pin}})
                if mode == "remote":
                    fetcher.fetch_deb(name, pin, url)
                return {"deb": pin}
    if "source" in spec:
        src = spec["source"]
        method = {"local": fetcher.local_git, "check": fetcher.preview_git,
                  "remote": fetcher.fetch_git}[mode]
        sha = method(spec["github"], src["branch"], src.get("commit"))
        if sha:
            return {"source": dict(github=spec["github"], branch=src["branch"], commit=sha)}
    if mode != "local":
        raise ValueError(f"{name}: no suitable upstream input")
    return None


def native():
    import bb.tinfoil
    from scripts.native_fetch import NativeFetch

    request = json.loads(Path("/run/rf/request").read_text())
    selected, mode = request["modules"], request["mode"]
    pins = {}
    with bb.tinfoil.Tinfoil() as tinfoil:
        tinfoil.prepare(config_only=True)
        fetcher = NativeFetch(tinfoil.config_data)
        for name, spec in selected.items():
            entry = choose(name, spec, mode, fetcher)
            if entry:
                pins[name] = entry
    Path("/run/rf/result").write_text(json.dumps(pins))


def report(name, label, entry):
    channel, pin = next(iter(entry.items()))
    print(name, label, channel, pin.get("version") or pin["commit"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    parser.add_argument("--board")
    parser.add_argument("--refresh", nargs="?", const="", metavar="MODULE")
    parser.add_argument("--check", action="store_true", help="preview upstream choices without downloading")
    args = parser.parse_args()
    if args.check and args.refresh is None:
        parser.error("--check requires --refresh")
    # Run the same platform checks as show/plan before contacting an upstream.
    selected, *_ = product.configure(args.path, args.board)
    module = args.refresh
    if module and module not in selected:
        raise ValueError(f"inactive or unknown module: {module}")
    if module:
        selected = {module: selected[module]}
    if args.refresh is not None:
        # A declared SHA needs no upstream query for a source-only preview.
        entries = {}
        if args.check:
            for name, spec in selected.items():
                if "deb" not in spec and spec["source"].get("commit"):
                    src = spec["source"]
                    entries[name] = {"source": dict(github=spec["github"], branch=src["branch"], commit=src["commit"])}
        pending = {name: spec for name, spec in selected.items() if name not in entries}
        if pending:
            entries.update(session(pending, "check" if args.check else "remote"))
        for name, entry in entries.items():
            fixed = "source" in entry and selected[name]["source"].get("commit")
            label = "declared (unverified)" if fixed else "preview"
            report(name, label if args.check else "refreshed", entry)
    if not args.check:
        pins = inputs(selected, "prepare" if args.refresh is None else "local")
        for name, entry in pins.items():
            report(name, "selected", entry)


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["--native"]:
            native()
        else:
            main()
    except (yaml.YAMLError, OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.CalledProcessError) as exc:
        sys.exit(f"RoboForge modules: {exc}")
