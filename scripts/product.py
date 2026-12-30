# SPDX-License-Identifier: GPL-3.0-or-later
"""Resolve product overlays into a native kas include, never a task graph."""

import hashlib
import ipaddress
import json
import re
import subprocess
import sys
import uuid
from pathlib import Path

import yaml

from scripts.boards import board_key, public_id

ROOT = Path(__file__).resolve().parents[1]


def merge(left, right):
    result = left.copy()
    for k, v in right.items():
        old = result.get(k)
        result[k] = merge(old, v) if isinstance(old, dict) and isinstance(v, dict) else v
    return result


class UniqueLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        result = super().construct_mapping(node, deep)
        if len(result) != len(node.value):
            raise ValueError("duplicate YAML key")
        return result


def load_yaml(path):
    try:
        return yaml.load(path.read_text(), Loader=UniqueLoader)
    except yaml.YAMLError as exc:
        raise ValueError(f"invalid YAML in {path.name}") from exc


def network_access(net):
    flags = [net["enabled"], net["wifi"], net["nm_network_access"]["enabled"]]
    if not all(isinstance(value, bool) for value in flags):
        raise ValueError("network flags must be boolean")
    return all(flags)


def controlled_modules(data):
    # System features own activation of their mandatory packages.
    return {"nm-network-access": network_access(data["system"]["network"])}


def read(path, parents=()):
    path = path.resolve()
    if path.name.endswith(".lock.yml"):
        raise ValueError("a product lock cannot be included as configuration")
    if path in parents:
        raise ValueError(f"cyclic include: {path.name}")
    data = load_yaml(path)
    if not isinstance(data, dict):
        raise ValueError(f"expected a mapping: {path.name}")
    # Track the defining file, never interpolate a password into kas or BitBake.
    # A child can replace either form of an inherited credential.
    account = data.get("user")
    if isinstance(account, dict):
        if "password" in account:
            value = account["password"]
            if "password_file" in account:
                raise ValueError("choose user.password or user.password_file in one recipe")
            if not isinstance(value, str) or not value or any(c in value for c in "\0\r\n"):
                raise ValueError("user.password must be a nonempty single-line string")
            account["password"], account["password_file"] = path, None
        elif "password_file" in account:
            account["password"] = None
    result = {}
    bases = data.pop("extends", [])
    if not isinstance(bases, list):
        raise ValueError("extends must be a list of relative paths")
    for base in bases:
        result = merge(result, read(path.parent / base, (*parents, path)))
    return merge(result, data)


def name(value):
    if not isinstance(value, str) or not re.fullmatch("[a-z0-9][a-z0-9-]*", value):
        raise ValueError(f"invalid identifier: {value!r}")
    return value


def fields(data, keys, where):
    if not isinstance(data, dict):
        raise ValueError(f"{where} must be a mapping")
    for key in data:
        if key not in keys:
            raise ValueError(f"unknown {where} field {key}")


def packages(items):
    if not isinstance(items, list) or not all(
        isinstance(p, str) and re.fullmatch(r"[a-z0-9][a-z0-9+.-]+", p) for p in items
    ):
        raise ValueError("expected a list of Debian package names")
    return " ".join(dict.fromkeys(items))


def layers(items):
    if not isinstance(items, list):
        raise ValueError("layers must be a list")
    for path in items:
        if not re.fullmatch(r"[A-Za-z0-9_./+-]+", path) or ".." in path.split("/") or path.startswith("/"):
            raise ValueError(f"invalid layer path: {path}")
    return dict.fromkeys(items)


def options(values, defaults, prefix):
    """Translate only fields published by the selected provider."""
    fields(values, defaults, prefix)
    for key, default in defaults.items():
        value = values.get(key, default)
        var = prefix + "_" + name(key.replace("_", "-")).upper().replace("-", "_")
        if isinstance(default, dict):
            yield from options(value, default, var)
            continue
        # Tri-state options accept the provider default or an explicit switch.
        if default == "auto":
            if type(value) is not bool and value != "auto":
                raise ValueError(f"expected auto or a boolean for {var}")
        elif type(value) is not type(default):
            raise ValueError(f"invalid type for {var}")
        if isinstance(value, bool):
            value = int(value)
        elif isinstance(value, list):
            value = packages(value)
        elif not re.fullmatch("[a-z0-9_.+-]+", value):
            raise ValueError(f"invalid value for {var}")
        yield f'{var} = "{value}"'


def local_file(path, suffix):
    if (not isinstance(path, str) or not re.fullmatch(r"local/[a-zA-Z0-9_./-]+", path)
            or ".." in Path(path).parts or not path.endswith(suffix)):
        raise ValueError(f"expected a local/*{suffix} input")
    return "/work/" + path


def system_options(system, user, ssh, disk, extra_layers):
    fields(system, ("hostname", "locale", "timezone", "network", "storage"), "system")
    fields(user, ("name", "autologin", "groups", "device_access", "linger", "sudo",
                  "password", "password_file", "calibration_files"), "user")
    fields(ssh, ("enabled", "password_authentication", "authorized_keys", "login_key", "host_key", "client_alias"), "ssh")
    net, storage, login = system["network"], system["storage"], user["autologin"]
    fields(net, ("enabled", "wifi", "mdns", "time_sync", "networkmanager", "nm_network_access"),
           "system.network")
    native, access = net["networkmanager"], net["nm_network_access"]
    fields(native, ("profiles", "wifi_powersave"), "system.network.networkmanager")
    fields(access, ("enabled", "config_file"), "system.network.nm_network_access")
    fields(storage, ("expand_root",), "system.storage")
    fields(login, ("console", "serial", "desktop"), "user.autologin")
    for group in ({k: net[k] for k in net if k not in ("networkmanager", "nm_network_access")},
                  {"enabled": access["enabled"]},
                  storage, login, {k: user[k] for k in ("device_access", "linger")},
                  {"enabled": ssh["enabled"]}):
        if any(type(v) is not bool for v in group.values()):
            raise ValueError("expected a boolean system or user switch")
    if not re.fullmatch(r"(C|[a-z]{2}_[A-Z]{2})\.UTF-8", system["locale"]):
        raise ValueError("expected a UTF-8 locale")
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_+-]*(/[A-Za-z0-9_+-]+)*", system["timezone"]):
        raise ValueError("invalid timezone")
    account, groups, sudo = user["name"], user["groups"], user["sudo"]
    if not isinstance(account, str) or (account and not re.fullmatch("[a-z][a-z0-9_]{0,30}", account)):
        raise ValueError("invalid user.name")
    if account == "root" or sudo not in ("disabled", "password", "passwordless"):
        raise ValueError("expected a non-root account and a valid sudo policy")
    if not isinstance(groups, list) or not all(isinstance(g, str) and re.fullmatch("[a-z_][a-z0-9_-]*", g)
                                               for g in groups):
        raise ValueError("expected a list of user groups")
    keys, password = ssh["authorized_keys"], user["password_file"] or user.get("password")
    if not account and (keys or password or groups or sudo != "disabled" or user["linger"] or any(login.values())):
        raise ValueError("a non-root login user is required")
    password_auth = ssh.get("password_authentication", ssh["enabled"])
    if type(password_auth) is not bool or (password_auth and not ssh["enabled"]):
        raise ValueError("SSH password authentication requires enabled SSH and a boolean")
    if ssh["enabled"] and not account:
        raise ValueError("SSH requires a non-root account")
    if not password and (sudo == "password" or password_auth):
        raise ValueError("password authentication requires user.password")
    if not isinstance(keys, list) or (keys and not ssh["enabled"]):
        raise ValueError("SSH access requires ssh.enabled and a list of public keys")

    calibration = user.get("calibration_files", [])
    if not isinstance(calibration, list) or (calibration and not account):
        raise ValueError("user.calibration_files requires a list and a login account")
    if calibration:
        paths = [local_file(p, ".yaml") for p in calibration]
        if len({Path(p).name for p in paths}) != len(paths) or not all(
                re.fullmatch(r"/work/local/(?:[a-zA-Z0-9_-]+/)*calibration/[a-zA-Z0-9_-]+[.]yaml", p)
                for p in paths):
            raise ValueError("expected uniquely named local/.../calibration/*.yaml files")
        yield f'RF_CALIBRATION_FILES = "{" ".join(paths)}"'

    powersave = native["wifi_powersave"]
    if powersave not in ("default", "disable", "enable"):
        raise ValueError("networkmanager.wifi_powersave must be default, disable or enable")
    if powersave != "default":
        if not (net["enabled"] and net["wifi"]):
            raise ValueError("wifi_powersave requires networking and Wi-Fi")
        yield 'RF_WIFI_POWERSAVE = "2"' if powersave == "disable" else 'RF_WIFI_POWERSAVE = "3"'

    profiles = native["profiles"]
    if not isinstance(profiles, list) or (profiles and not net["enabled"]):
        raise ValueError("network profiles require an enabled network and a list of keyfiles")
    if profiles:
        paths = [local_file(p, ".nmconnection") for p in profiles]
        if len({Path(p).name for p in paths}) != len(paths):
            raise ValueError("network profile filenames must be unique")
        yield f'RF_NETWORK_PROFILES = "{" ".join(paths)}"'

    enabled = network_access(net)
    fragment = access["config_file"]
    if fragment == "config/network/example.yaml":
        # A disabled module also drops the inherited public example.
        if enabled:
            yield f'RF_NM_NETWORK_ACCESS_CONFIG = "/work/{fragment}"'
    elif fragment is not None:
        if not enabled:
            raise ValueError("config_file requires enabled networking, Wi-Fi and nm_network_access")
        yield f'RF_NM_NETWORK_ACCESS_CONFIG = "{local_file(fragment, ".yaml")}"'
    if enabled:
        extra_layers["layers/meta-roboforge-modules"] = None
        yield "require conf/features/nm-network-access.inc"
    yield f'RF_NM_NETWORK_ACCESS = "{int(enabled)}"'
    if "client_alias" in ssh or (disk and ssh["enabled"]):
        alias = name(ssh.get("client_alias", system["hostname"]))
        if not disk or not ssh["enabled"] or len(alias) > 63 or alias.endswith("-"):
            raise ValueError("ssh.client_alias requires an SSH image")
        yield f'RF_SSH_CLIENT_ALIAS = "{alias}"'
    for role in ("login", "host"):
        path = ssh.get(role + "_key")
        if path is not None:
            if not ssh["enabled"]:
                raise ValueError(f"{role}_key requires ssh.enabled")
            yield f'RF_{role.upper()}_KEY = "{local_file(path, ".key")}"'
        mode = "provisioned" if path else ("firstboot" if role == "host" else "build")
        if role == "login" and not path and keys:
            mode = "external"
        yield f'RF_SSH_{role.upper()}_MODE = "{mode if ssh["enabled"] else "disabled"}"'
    if ssh["host_key"] and (ssh["host_key"] == ssh.get("login_key") or ssh["host_key"] + ".pub" in keys):
        raise ValueError("login and host identities must differ")

    switches = {"NETWORK": net["enabled"], "EXPAND_ROOT": disk and storage["expand_root"],
                "SSH": ssh["enabled"], "SSH_PASSWORD": password_auth,
                "DEVICE_ACCESS": user["device_access"], "LINGER": user["linger"]}
    for key in ("wifi", "mdns", "time_sync"):
        switches[key.upper()] = net["enabled"] and net[key]
    switches.update({"AUTOLOGIN_" + k.upper(): v for k, v in login.items()})
    for key, value in switches.items():
        yield f'RF_{key} = "{int(value)}"'
    yield f'RF_LOCALE = "{system["locale"]}"'
    yield f'RF_TIMEZONE = "{system["timezone"]}"'
    yield f'RF_USER = "{account}"'
    yield f'RF_SUDO = "{sudo}"'
    yield f'RF_USER_GROUPS = "{" ".join(dict.fromkeys(groups))}"'
    if keys:
        paths = dict.fromkeys(local_file(key, ".pub") for key in keys)
        yield f'RF_AUTHORIZED_KEYS = "{" ".join(paths)}"'
    if user["password_file"] is not None:
        yield f'RF_PASSWORD_FILE = "{local_file(user["password_file"], ".hash")}"'
    elif password:
        # BitBake checks and consumes this file inside the /work mount.
        password = Path("/work") / password.relative_to(ROOT)
        if not re.fullmatch(r"/[a-zA-Z0-9_./+-]+", str(password)):
            raise ValueError("invalid password recipe path")
        yield f'RF_PASSWORD_RECIPE = "{password}"'


def provider(pn, spec, entry):
    if "deb" in entry or spec["source"]["build"] != "recipe":
        yield f'LICENSE:pn-{pn} = "{spec.get("license", "CLOSED")}"'
        if "machine" in spec:
            machines = spec["machine"]
            match = machines[0] if len(machines) == 1 else "(" + "|".join(machines) + ")"
            yield f'COMPATIBLE_MACHINE:pn-{pn} = "^{match}$"'
    if "deb" in entry:
        pin = entry["deb"]
        if spec["deb"].get("depends"):
            yield f'DEPENDS:append:pn-{pn} = " {packages(spec["deb"]["depends"])}"'
        yield f'RF_BINARY_MODULES:append = " {pn}"'
        yield f'RF_RELEASE_REPO:pn-{pn} = "{pin["github"]}"'
        yield f'RF_RELEASE_VERSION:pn-{pn} = "{pin["version"]}"'
        yield f'RF_RELEASE_SHA256:pn-{pn} = "{pin["sha256"]}"'
        yield f'RF_RELEASE_ARCH:pn-{pn} = "{pin["architecture"]}"'
        return
    pin = entry["source"]
    yield f'RF_GIT_URI_{pn} = "git://github.com/{pin["github"]}.git;protocol=https"'
    yield f'RF_GIT_BRANCH_{pn} = "{pin["branch"]}"'
    yield f'RF_GIT_REV_{pn} = "{pin["commit"]}"'
    source = spec["source"]
    if source["build"] == "recipe":
        return
    yield f'RF_GENERIC_MODULES:append = " {pn}"'
    for key in ("depends", "provides"):
        if source.get(key):
            yield f'{key.upper()}:append:pn-{pn} = " {packages(source[key])}"'
    if source["build"] == "ros2":
        ros = source.get("ros2", {})
        yield f'RF_ROS2_MODULES:append = " {pn}"'
        for key in ("build_depends", "depends", "recipes"):
            deps = packages(ros.get(key, []))
            if key == "build_depends":
                underlay = [pkg for pkg in deps.split() if pkg.startswith("ros-jazzy-")]
                yield f'RF_ROS2_UNDERLAY:append = " {" ".join(underlay)}"'
            yield f'RF_ROS2_{key.upper()}:pn-{pn} = "{deps}"'
    if source.get("architecture", "any") == "all":
        yield f'DPKG_ARCH:pn-{pn} = "all"'
        yield f'ISAR_CROSS_COMPILE:pn-{pn} = "0"'


def configure(path, board=None):
    """Resolve the platform and packages without fetching managed inputs."""
    from scripts import modules
    data = modules.requirements(path)
    fields(data, ("board", "build", "kernel", "uboot", "hardware", "system", "features",
                  "user", "ssh", "layers", "modules", "packages", "native"), "product")
    board = name(board_key(data["board"] if board is None else board))
    source = ROOT / "config/boards" / (board + ".yml")
    if not source.is_file() or source.is_symlink():
        raise ValueError(f"unknown board: {board}")
    platform = read(source)
    build, kernel, system = data["build"], data.get("kernel", {}), data["system"]
    fields(build, ("target", "tasks", "jobs"), "build")
    fields(kernel, ("series", "preemption"), "kernel")
    task = name(build["target"])
    if task not in platform["targets"]:
        raise ValueError(f"{board} does not provide {task}")
    uboot = data.get("uboot", {})
    fields(uboot, ("policy",), "uboot")
    if uboot and "uboot" not in platform["targets"]:
        raise ValueError(f"{board} does not provide a bootloader")
    if "series" in platform:
        kernel = {"series": platform["series"][0], "preemption": "standard", **kernel}
        if kernel["series"] not in platform["series"] or kernel["preemption"] not in ("standard", "rt"):
            raise ValueError(f"unsupported kernel selection for {board}")
    elif kernel:
        raise ValueError(f"{board} does not provide a kernel")

    extra_layers = layers(data["layers"])
    output = {"header": {"version": 23}, "target": platform["targets"][task]}
    disk = task == "image"
    hostname = name(system["hostname"])
    if len(hostname) > 63 or hostname.endswith("-"):
        raise ValueError("invalid hostname")
    lines = [
        f'RF_PRODUCT_BOARD = "{public_id(board)}"',
        f'RF_HOSTNAME = "{hostname}"',
        f'IMAGE_FSTYPES = "{"wic" if disk else "tar"}"',
    ]
    if "policy" in uboot:
        # Only emit literal settings. Never interpolate recipe input into BitBake.
        policies = {
            "standard": 'RF_UBOOT_POLICY = "standard"',
            "unattended": 'RF_UBOOT_POLICY = "unattended"',
            "debug": 'RF_UBOOT_POLICY = "debug"',
        }
        mode = uboot["policy"]
        if not isinstance(mode, str) or mode not in policies:
            raise ValueError("uboot.policy must be standard, unattended or debug")
        lines.append(policies[mode])
    if kernel:
        lines.extend([f'RF_KERNEL_SERIES = "{kernel["series"]}"',
                      f'RF_KERNEL_PROFILE = "{kernel["preemption"]}"'])
    lines.extend(system_options(system, data["user"], data["ssh"], disk, extra_layers))
    for key, var in (("tasks", "BB_NUMBER_THREADS"), ("jobs", "PARALLEL_MAKE")):
        number = build[key]
        if number != "auto":
            if type(number) is not int or number < 1:
                raise ValueError(f"invalid build.{key}")
            value = f"-j {number}" if key == "jobs" else number
            lines.append(f'{var} = "{value}"')
    lines.extend(options(data["hardware"], platform["hardware"], "RF_HW"))

    # The board selects provider defaults in hardware-first order. Each
    # provider owns its native metadata, package names and distro policy.
    features = data["features"]
    providers = {}
    catalogs = platform["features"]
    for catalog in catalogs if isinstance(catalogs, list) else [catalogs]:
        entries = read(ROOT / catalog)
        duplicates = providers.keys() & entries.keys()
        if duplicates:
            raise ValueError(f"ambiguous feature providers: {sorted(duplicates)}")
        providers.update(entries)
    fields(features, providers, "features")
    active = []
    for key, defaults in providers.items():
        selected = features.get(key, {})
        # A provider may expose one mutually exclusive mode instead of a switch.
        if not isinstance(selected, dict):
            raise ValueError(f"{key} must be a mapping")
        schema = defaults.copy()
        provider_layers = schema.pop("provider_layers", [])
        if "modes" in schema:
            modes = schema.pop("modes")
            schema["mode"] = modes[0]
            mode = selected.get("mode", modes[0])
            if mode not in modes:
                raise ValueError(f"unsupported {key} mode: {mode}")
            enabled = mode != modes[0]
            if not enabled and any(selected.get(k, v) != v for k, v in schema.items()):
                raise ValueError(f"options require an active {key} mode")
        else:
            enabled = selected.get("enabled", schema["enabled"])
        values = list(options(selected, schema, "RF_FEATURE_" + name(key).upper()))
        if key == "ros2":
            discovery = selected.get("discovery", schema["discovery"])
            if discovery not in ("localhost", "subnet"):
                raise ValueError("ros2.discovery must be localhost or subnet")
            if (enabled and discovery == "localhost"
                    and selected.get("dds", {}).get("default") == "zenoh"):
                raise ValueError("Zenoh does not implement ROS_AUTOMATIC_DISCOVERY_RANGE")
            bind = selected.get("foxglove_bind", "disabled")
            if bind != "disabled":
                if not (enabled and selected.get("foxglove") and system["network"]["enabled"]):
                    raise ValueError("foxglove_bind requires ROS 2, Foxglove and networking")
                ip = ipaddress.IPv4Address(bind)
                if not ip.is_private or ip.is_unspecified or ip.is_loopback:
                    raise ValueError("expected a private Foxglove bind address")
        if enabled:
            extra_layers.update(layers(provider_layers))
            lines.extend(values)
            lines.append(f"require conf/features/{key}.inc")
            active.append(key)
    lines.append(f'RF_FEATURES = "{" ".join(active)}"')

    selected = modules.select(data)
    if disk:
        # Stable across renames and credentials. Never hash private input files.
        layout = [board, kernel, active, sorted(selected)]
        partuuid = uuid.uuid5(uuid.NAMESPACE_URL, "roboforge/" + json.dumps(layout, sort_keys=True))
        lines.extend(['RF_SPLIT_BOOT = "1"', f'RF_ROOT_PARTUUID = "{partuuid}"'])
    compatible = {board, platform.get("soc_family"), platform.get("soc"), platform.get("som")}
    for pn, spec in selected.items():
        if "machine" in spec and compatible.isdisjoint(spec["machine"]):
            raise ValueError(f"{pn}: incompatible with {board}, requires {', '.join(spec['machine'])}")
    provider_index = len(lines)
    native = data.get("native", {})
    if not isinstance(native, dict):
        raise ValueError("expected a native package mapping")
    installed = modules.installation(selected, platform)
    if selected:
        extra_layers["layers/meta-roboforge-modules"] = None
        name(path.stem)
    for pn, settings in native.items():
        packages([pn])
        if pn in data["modules"] or pn in installed:
            raise ValueError(f"{pn} already belongs to the selected modules or board")
        fields(settings, ("inputs",), pn)
        installed.append(pn)
        installed.extend(platform.get("module_extras", {}).get(pn, []))
    for pn in [*selected, *native]:
        module = native[pn] if pn in native else data["modules"][pn]
        if module.get("config_file") is not None:
            site = module["site"]
            fields(site, ("key", "suffix", "requires", "network", "calibration"), "site")
            key = name(site.get("key")).upper().replace("-", "_")
            required = site.get("requires", [])
            # A site can use a metapackage or an explicit set of components.
            groups = required if required and isinstance(required[0], list) else [required]
            choices = [set(packages(group).split()) for group in groups]
            if not any(group <= set(installed) for group in choices) or (site.get("network") and not system["network"]["enabled"]):
                raise ValueError(f"{pn}: missing site configuration prerequisites")
            if "calibration" in site:
                filename = site["calibration"]
                match = next((p for p in data["user"].get("calibration_files", []) if Path(p).name == filename), None)
                if not match:
                    raise ValueError(f"{pn}: missing calibration file {filename}")
                role = name(Path(filename).stem).upper().replace("-", "_")
                lines.append(f'RF_{key}_{role} = "{local_file(match, ".yaml")}"')
            if site.get("suffix") not in (".conf", ".yaml"):
                raise ValueError("unsupported site configuration suffix")
            config = local_file(module["config_file"], site["suffix"])
            lines.append(f'RF_{key}_CONFIG = "{config}"')
        for key, item in module.get("inputs", {}).items():
            if pn == "camio" and key == "config":
                if module.get("config_file") is not None:
                    raise ValueError("camio: choose inputs.config or VIO config_file")
                if not {"rk-camio", "rk-camio-full"}.intersection(installed):
                    raise ValueError("camio config requires the capture package")
                lines.append(f'RF_CAMIO_GENERIC_CONFIG = "{local_file(item, ".yaml")}"')
                continue
            if not re.fullmatch(r"[a-zA-Z0-9_./+-]+", item) or ".." in item.split("/") or item.startswith("/"):
                raise ValueError(f"invalid input for {pn}")
            var = name(key.replace("_", "-")).upper().replace("-", "_")
            lines.append(f'RF_INPUT_{var}:pn-{pn} = "/work/{item}"')
    if installed:
        lines.append(f'IMAGE_INSTALL:append = " {packages(installed)}"')
    if extra_layers:
        output["repos"] = {"roboforge": {"layers": extra_layers}}
    extras = packages(data["packages"])
    if extras:
        lines.append(f'IMAGE_PREINSTALL:append = " {extras}"')
    return selected, platform["kas"], output, lines, provider_index


def resolve(path, pins=None, action="local", board=None, existing=None):
    from scripts import modules
    selected, base, output, lines, provider_index = configure(path, board)
    if existing:
        saved = load_yaml(existing)["local_conf_header"]["zz_rf_product"]
        if lines[0] not in saved.splitlines():
            raise ValueError("board changed or unknown, preserve build/ before switching boards")
    if pins is None:
        pins = modules.inputs(selected, action)
    else:
        modules.validate(selected, pins)
    providers = ["RF_MODULE_INPUTS = '" + json.dumps(pins, sort_keys=True) + "'"]
    owners = {}
    for pn, spec in selected.items():
        entry = pins[pn]
        aliases = [] if "deb" in entry else spec["source"].get("provides", [])
        for package in [pn, *aliases]:
            if owners.setdefault(package, pn) != pn:
                raise ValueError(f"{package}: multiple module providers")
        providers.extend(provider(pn, spec, entry))
    lines[provider_index:provider_index] = providers
    # kas sorts local_conf_header entries by key. Product overrides must
    # follow both "roboforge" (parallelism) and "target_archive" (APT).
    output["local_conf_header"] = {"zz_rf_product": "\n".join(lines) + "\n"}
    return base, output


def module_inputs(saved):
    header = saved["local_conf_header"]["zz_rf_product"]
    match = re.search(r"^RF_MODULE_INPUTS = '(.*)'$", header, re.MULTILINE)
    if not match:
        raise ValueError("missing build inputs; cannot finish this job")
    return json.loads(match.group(1))


def provenance(builder, header, base=None):
    def git(*args):
        return subprocess.check_output(["git", "-C", ROOT, *args], text=True).strip()

    # Explicit list: never hash the whole recipe, site files or network settings.
    keys = {"RF_PRODUCT_BOARD", "RF_ROOT_PARTUUID", "RF_FEATURES", "RF_FEATURE_DESKTOP_MODE", "RF_FEATURE_ROS2_DISTRIBUTION",
            "RF_KERNEL_PROFILE", "RF_KERNEL_SERIES", "RF_UBOOT_POLICY", "RF_SSH_HOST_MODE",
            "RF_SSH_LOGIN_MODE", "RF_SSH_PASSWORD", "RF_SUDO", "IMAGE_INSTALL:append",
            "IMAGE_PREINSTALL:append", "MACHINE"}
    public = sorted(line for line in header.splitlines() if line.partition(" = ")[0] in keys)
    repo = (ROOT / ".git").exists()
    origin = {
        "integration": git("rev-parse", "HEAD") if repo else None,
        "dirty": bool(git("status", "--porcelain")) if repo else None,
        "builder": builder,
        "isar": load_yaml(ROOT / "kas/base.yml")["repos"]["isar"]["commit"],
        "config_sha256": hashlib.sha256("\n".join(public).encode()).hexdigest(),
    }
    # Record only pinned revisions of board layers, never paths or URLs.
    if base:
        for name, layer in load_yaml(ROOT / base).get("repos", {}).items():
            if name not in ("roboforge", "isar") and re.fullmatch("[0-9a-f]{40}", layer.get("commit", "")):
                origin.setdefault("bsp", {})[name] = layer["commit"]
    return origin


def render(path, output, previous=None, action="local", builder=None, board=None, existing=None):
    pins = None
    if previous:
        saved = load_yaml(previous)
        pins = module_inputs(saved)
    base, overlay = resolve(path, pins, action, board, existing)
    headers = overlay["local_conf_header"]
    if previous:
        if "rf_job" in saved["local_conf_header"]:
            headers["rf_job"] = saved["local_conf_header"]["rf_job"]
    elif builder:
        header = headers["zz_rf_product"]
        if re.search(r'^RF_PASSWORD_RECIPE = "/work/config/(products|overlays)/|'
                     r'^RF_NM_NETWORK_ACCESS_CONFIG = "/work/config/network/example.yaml"', header, re.M):
            print("Public development credentials inherited. Isolate the network and replace them "
                  "before deployment.", file=sys.stderr)
        headers["rf_job"] = "RF_PROVENANCE = '" + json.dumps(provenance(builder, header, base)) + "'\n"
    if previous and overlay != saved:
        raise ValueError("product changed since build")
    if not previous:
        output.write_text(yaml.safe_dump(overlay, sort_keys=False))
    return base


if __name__ == "__main__":
    try:
        path, output = map(Path, sys.argv[1:3])
        action = sys.argv[3]
        existing = Path("build/product.yml")
        print(render(path, output, output if action == "finish" else None,
                     "prepare" if action == "build" else "local", sys.argv[4] if len(sys.argv) > 4 else None,
                     (sys.argv[5] or None) if len(sys.argv) > 5 else None,
                     existing if action in ("build", "offline") and existing.exists() else None))
    except (ValueError, OSError, yaml.YAMLError, TypeError, KeyError, AttributeError, subprocess.CalledProcessError) as exc:
        sys.exit(f"RoboForge product: {exc}")
