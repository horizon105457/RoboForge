#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Inspect a completed RoboForge SD/MMC Wic without mounting or changing it."""
import argparse
import hashlib
import json
import os
import re
import struct
import subprocess
import tempfile
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path

from scripts.boards import PUBLIC, board_key


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def digest(file, offset, size):
    file.seek(offset)
    h = hashlib.sha256()
    while size:
        block = file.read(min(1 << 20, size))
        require(block, "truncated image")
        h.update(block)
        size -= len(block)
    return h.hexdigest()


def check_bmap(image, file):
    tree = ET.parse(str(image) + ".bmap")
    size = image.stat().st_size
    block = int(tree.findtext("BlockSize"))
    require(size == int(tree.findtext("ImageSize")), "bmap size")
    require(tree.findtext("ChecksumType").strip() == "sha256", "bmap algorithm")
    checksum = tree.findtext("BmapFileChecksum").strip().encode()
    raw = Path(str(image) + ".bmap").read_bytes().replace(checksum, b"0" * 64, 1)
    require(hashlib.sha256(raw).hexdigest().encode() == checksum, "bmap checksum")
    count = end = 0
    for entry in tree.findall("./BlockMap/Range"):
        bounds = list(map(int, entry.text.split("-")))
        start, last = bounds[0], bounds[-1]
        require(end <= start <= last < (size + block - 1) // block, "bmap range")
        end = last + 1
        count += end - start
        length = min(size, end * block) - start * block
        require(digest(file, start * block, length) == entry.get("chksum"), "bmap digest")
    print(f"bmap: {count * block} bytes in {len(tree.findall('./BlockMap/Range'))} ranges")
    require(count == int(tree.findtext("MappedBlocksCount")) > 0, "mapped blocks")


def partition(file, num):
    file.seek(2 * 512 + 128 * (num - 1))
    raw = file.read(128)
    start, last, flags = struct.unpack_from("<QQQ", raw, 32)
    return (start * 512, (last + 1 - start) * 512, flags,
            str(uuid.UUID(bytes_le=raw[16:32])), raw[56:].decode("utf-16le").strip("\0"))


def inspect(fs, command):
    return subprocess.check_output(["debugfs", "-R", command, fs], stderr=subprocess.DEVNULL)


def extract(file, part, path):
    start, size = part[:2]
    file.seek(start)
    with path.open("xb") as dst:
        while size:
            buf = file.read(min(size, 1 << 20))
            require(buf, "missing partition bytes")
            if buf.count(0) != len(buf):
                dst.write(buf)
            else:
                dst.seek(len(buf), 1)
            size -= len(buf)
        dst.truncate()
    subprocess.run(["e2fsck", "-fn", path], check=True)
    info = subprocess.check_output(["dumpe2fs", "-h", path], text=True, stderr=subprocess.DEVNULL)
    require("has_journal" in info, "ext4 journal missing")
    free = int(re.search(r"Free blocks:\s+(\d+)", info)[1])
    reserved = int(re.search(r"Reserved block count:\s+(\d+)", info)[1])
    block = int(re.search(r"Block size:\s+(\d+)", info)[1])
    print(path.name, "free KiB:", free * block // 1024,
          "excluding reserved KiB:", max(0, free - reserved) * block // 1024)
    return re.search(r"Filesystem UUID:\s+(\S+)", info)[1]


CM5 = dict(soc_family="rk3588", soc="rk3588s", som="orangepi-cm5", model_platform="rk3588")
YR7635 = "yr7635-main-v20"
YR_CORE = dict(soc_family="rk3576", soc="rk3576", som="yr7635-core", model_platform=None)
BOARD_TREES = {
    "orangepi-cm5-base": {"base": "base/rk3588s-orangepi-cm5-base"},
    "orangepi-cm5-minicore-v2": {mux: mux + "/rk3588s-orangepi-cm5-minicore" for mux in ("i2c5", "uart1")},
    YR7635: {"main-v20": "rk3576-yr7635-main-v20"},
}


def boot_layout(file, machine):
    """Return BOOT, ROOTFS and the permitted raw loader windows in bytes."""
    require(machine in BOARD_TREES, "unknown boot layout")
    mib = 1 << 20
    start = 32 * 1024
    if machine == YR7635:
        loaders = [("u-boot-rockchip.bin", start, 16 * mib)]
        first = 1
    else:
        uboot = partition(file, 1)
        require(uboot[4] == "UBOOT" and uboot[:2] == (8 * mib, 8 * mib)
                and not uboot[2] & 4, "UBOOT partition")
        loaders = [("idbloader.img", start, 8 * mib), ("u-boot.itb", 8 * mib, 16 * mib)]
        first = 2
    boot = partition(file, first)
    root = partition(file, first + 1)
    require(boot[4] == "BOOT" and boot[:2] == (16 * mib, 256 * mib) and boot[2] & 4, "BOOT partition")
    require(root[4] == "ROOTFS" and root[0] == 272 * mib and root[1] > 0 and not root[2] & 4,
            "ROOTFS partition")
    require(root[3] != str(uuid.UUID(int=0)) and root[3] != boot[3], "invalid ROOTFS PARTUUID")
    return boot, root, loaders


def check_loader(file, folder, loaders):
    for name, start, end in loaders:
        path = folder / name
        size = path.stat().st_size
        require(0 < size <= end - start, name + " outside reserved space")
        file.seek(start)
        data = path.read_bytes()
        require(data == file.read(size), name + " differs from U-Boot package")
        if folder.name == YR7635:
            for entry in (b"bootdelay=-2", b"bootcmd=bootflow scan -bG mmc0"):
                require(b"\0" + entry + b"\0" in data, "YR7635 missing " + entry.decode())


def boot_paths(menu, partuuid, machine):
    """Read Noble u-boot-menu output for a single non-interactive BOOT."""
    for key, expected in (("default", "l0"), ("prompt", "0"), ("timeout", "0"), ("label", "l0")):
        require(re.findall(rf"^{key}[ \t]+(\S+)$", menu, re.M) == [expected], menu)
    # In U-Boot, a top-level MENU directive sets prompt=1 again.
    header = re.split(r"^label[ \t]", menu, maxsplit=1, flags=re.M)[0]
    directives = re.findall(r"^[ \t]*(menu|prompt)[ \t]", header, re.M | re.I)
    require(directives and directives[-1].lower() == "prompt", "interactive extlinux header")
    require(re.findall(r"\broot=(\S+)", menu) == ["PARTUUID=" + partuuid], menu)
    require("console=ttyFIQ0,1500000n8" in menu.split(), "serial console")
    entries = re.findall(r"^[ \t]+(linux|initrd|fdt)[ \t]+(\S+)$", menu, re.M)
    paths = dict(entries)
    require(len(entries) == 3 and paths.keys() == {"linux", "initrd", "fdt"}, menu)
    match = re.fullmatch(r"/vmlinuz-([A-Za-z0-9._+-]+)", paths["linux"])
    require(match and ".." not in match[1], menu)
    rel = match[1]
    require(paths["initrd"] == "/initrd.img-" + rel, menu)
    trees = BOARD_TREES.get(machine, {})
    require(paths["fdt"] in {f"/dtb/{rel}/rockchip/{tree}.dtb" for tree in trees.values()}, "wrong board FDT")
    if machine == YR7635:
        args = re.findall(r"^[ \t]+append[ \t]+(.+)$", menu, re.M)
        require(len(args) == 1 and {"rootwait", "rw", "console=ttyFIQ0,1500000n8",
                                    "earlycon=uart8250,mmio32,0x2ad40000"} <= set(args[0].split()),
                "YR7635 eMMC and UART0 boot parameters")
    return rel, paths


def delivery_layout(image, loader):
    meta = image.parent / "delivery.json"
    if not meta.is_file():
        require(loader, "native Wic requires --uboot-deb")
        return image.parent.name, image.parent, image.parent, loader, None
    info = json.loads(meta.read_text())
    require(info["machine"] in BOARD_TREES and image.name == info["image"] == "image.wic",
            "wrong board or image name")
    boot = image.parent / "boot"
    if not loader:
        candidates = list(boot.glob("u-boot-" + info["machine"] + "_*.deb"))
        require(len(candidates) == 1, "expected one U-Boot package")
        loader = candidates[0]
    return info["machine"], boot, image.parent / "manifest", loader, info


def check_home(root, user, models, calibration=None):
    require(re.fullmatch("[a-z][a-z0-9_]{0,30}", user) and user != "root", "invalid account")
    entry, = [line.split(":") for line in inspect(root, "cat /etc/passwd").decode().splitlines()
              if line.startswith(user + ":")]
    uid, gid, home = int(entry[2]), int(entry[3]), entry[5]
    require(uid >= 1000 and home == "/home/" + user, "login home")
    directories = ["apps", "dev", "data", ".config", ".local", ".local/bin", "models"]
    if calibration:
        directories.append("data/calibration")
    for name in directories:
        attrs = inspect(root, f"stat {home}/{name}")
        if name == "models" and not models:
            require(not attrs, "unexpected models directory")
            continue
        require(b"Type: directory" in attrs and re.search(rb"Mode:\s+0700\b", attrs) and
                re.search(rf"User:\s+{uid}\s+Group:\s+{gid}\b", attrs.decode()), name)
    for name, expected in (calibration or {}).items():
        require(re.fullmatch(r"[a-zA-Z0-9_-]+[.]yaml", name), "invalid calibration filename")
        path = f"{home}/data/calibration/{name}"
        attrs = inspect(root, "stat " + path)
        require(b"Type: regular" in attrs and re.search(rb"Mode:\s+0600\b", attrs)
                and re.search(rf"User:\s+{uid}\s+Group:\s+{gid}\b", attrs.decode()), path)
        data = inspect(root, "cat " + path)
        require(data and hashlib.sha256(data).hexdigest() == expected, "calibration mismatch: " + name)
    if calibration:
        print("Verified calibration files:", len(calibration))


MODULE_CONFIG_FILES = {
    "telemetry-agent": ("telemetry-agent.conf", b"0600"),
    "proxy-manager": ("proxy-manager.conf", b"0644"),
    "rkrobot-yolo": ("config.yaml", b"0644"),
    "rkrobot-llm": ("config.yaml", b"0644"),
}


def check_module_configs(root, installed, configs, required):
    for name in required:
        require(name in configs, "missing site configuration: " + name)
    for name, expected in configs.items():
        require(name in MODULE_CONFIG_FILES and name in installed, "unexpected module configuration")
        filename, mode = MODULE_CONFIG_FILES[name]
        path = f"/etc/{name}/{filename}"
        attrs = inspect(root, "stat " + path)
        require(b"Type: regular" in attrs and re.search(rb"Mode:\s+" + mode + rb"\b", attrs)
                and re.search(rb"User:\s+0\s+Group:\s+0\b", attrs), "configuration permissions: " + name)
        data = inspect(root, "cat " + path)
        require(data and hashlib.sha256(data).hexdigest() == expected, "configuration mismatch: " + name)
        print("Verified site configuration:", name)


def check_station(root, installed, info):
    if info.get("ros_discovery"):
        scope = {"localhost": b"LOCALHOST", "subnet": b"SUBNET"}[info["ros_discovery"]]
        env = inspect(root, "cat /etc/environment.d/50-ros2.conf")
        local = scope == b"LOCALHOST" and b"RMW_IMPLEMENTATION=rmw_cyclonedds_cpp" in env.split()
        if local:
            xml = inspect(root, "cat /etc/ros/cyclonedds-local.xml")
            require(b'NetworkInterface name="lo"' in xml and b"<AllowMulticast>false</AllowMulticast>" in xml,
                    "invalid Cyclone DDS local interface")
        for path in ("/etc/environment.d/50-ros2.conf", "/etc/profile.d/50-ros2.sh",
                     "/etc/systemd/system.conf.d/65-roboforge-ros2.conf"):
            fields = inspect(root, "cat " + path).split()
            require(b"ROS_AUTOMATIC_DISCOVERY_RANGE=" + scope in fields, "ROS discovery mismatch in " + path)
            if local:
                require(b"CYCLONEDDS_URI=file:///etc/ros/cyclonedds-local.xml" in fields,
                        "missing Cyclone DDS configuration in " + path)
    if info.get("foxglove"):
        require("ros-jazzy-foxglove-bridge" in installed, "missing Foxglove bridge")
    bridge = info.get("foxglove_service")
    camera = info.get("vio_config_sha256")
    generic = info.get("camera_config_sha256")
    if camera or generic:
        require(not (camera and generic), "conflicting camera configurations")
        group = re.search(rb"^video:[^:]*:(\d+):", inspect(root, "cat /etc/group"), re.M)
        require(group, "missing video group")
        configs = {"/etc/camio/camera.yaml": camera or generic}
        if camera:
            configs["/etc/camio/calibration/vio/rig.yaml"] = info.get("calibration", {}).get("rig.yaml")
        for path, digest in configs.items():
            attrs = inspect(root, "stat " + path)
            require(b"Type: regular" in attrs and re.search(rb"Mode:\s+0640\b", attrs)
                    and re.search(rb"User:\s+0\s+Group:\s+" + group[1] + rb"\b", attrs),
                    "camera permissions in " + path)
            require(hashlib.sha256(inspect(root, "cat " + path)).hexdigest() == digest,
                    "camera digest mismatch in " + path)
    if generic:
        require(not inspect(root, "stat /etc/systemd/system/sockets.target.wants/rk-camio@vio.socket")
                and b"rk-camio-preview@vio" not in inspect(
                    root, "cat /etc/NetworkManager/dispatcher.d/85-roboforge-station"),
                "unexpected VIO activation")
    if not (bridge or camera):
        return
    path = "/etc/NetworkManager/dispatcher.d/85-roboforge-station"
    attrs = inspect(root, "stat " + path)
    require(b"Type: regular" in attrs and re.search(rb"Mode:\s+0755\b", attrs)
            and re.search(rb"User:\s+0\s+Group:\s+0\b", attrs), "station dispatcher permissions")
    dispatcher = inspect(root, "cat " + path)
    if bridge:
        unit = inspect(root, "cat /etc/systemd/system/foxglove-bridge.service")
        require(info.get("foxglove") and b"start foxglove-bridge.service" in dispatcher
                and b"capabilities:=[connectionGraph]" in unit, "missing observation bridge policy")
    if camera:
        require(b"start rk-camio-preview@vio.service" in dispatcher and b"Type: symlink" in inspect(
            root, "stat /etc/systemd/system/sockets.target.wants/rk-camio@vio.socket"),
            "VIO socket or preview disabled")


def check_models(root, installed, platform):
    """Stream model weights without invoking the inference services."""
    for kind, name, runtime in [("yolo", "model.rknn", "2.5.0"), ("llm", "model.rkllm", "1.2.3")]:
        package = f"rkrobot-{kind}-model"
        if package not in installed:
            continue
        folder = "/usr/share/roboforge/models/" + kind
        raw = inspect(root, f"cat {folder}/manifest.json")
        meta = json.loads(raw)
        require(meta["platform"] == platform and meta["runtime"] == runtime and
                set(meta["artifacts"]) == {name}, package + " manifest")
        suffix = f'+r{meta["revision"]}.' + hashlib.sha256(raw).hexdigest()[:12]
        require(installed[package].endswith(suffix), package + " revision")
        require(inspect(root, f"cat /usr/share/doc/{package}/copyright").strip(), package + " NOTICE")
        entry = meta["artifacts"][name]
        with subprocess.Popen(["debugfs", "-R", f"cat {folder}/{name}", root],
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as reader:
            sha = hashlib.sha256()
            size = 0
            for chunk in iter(lambda: reader.stdout.read(1 << 20), b""):
                sha.update(chunk)
                size += len(chunk)
            require(reader.wait() == 0 and size > 0 and size == entry["bytes"] and
                    sha.hexdigest() == entry["sha256"], package + " payload mismatch")
        print(package, installed[package], size, "bytes verified")


def installed_packages(status, kernel_meta):
    installed = {}
    rga_abi = False
    for paragraph in status.split("\n\n"):
        if "Status: install ok installed" in paragraph:
            record = dict(re.findall(r"^(Package|Version): (.+)$", paragraph, re.M))
            installed[record["Package"]] = record["Version"]
            if record["Package"] == kernel_meta:
                provides = re.findall(r"^Provides: (.+)$", paragraph, re.M)
                rga_abi = any("rockchip-rga-abi (= 1.3.13)" in line.split(", ") for line in provides)
    require("rk-camio-rga" not in installed or rga_abi, "missing kernel RGA ABI provider")
    return installed


def check_inventory(image, status, kernel_meta):
    installed = installed_packages(status, kernel_meta)
    require(installed, "empty inventory")
    for base in (str(image), str(image.with_suffix(""))):
        manifest = Path(base + ".manifest").read_text().splitlines()
        require({entry[2].split(":")[0]: entry[3] for entry in
                 (line.split("|") for line in manifest)} == installed, "manifest mismatch")
        cdx = json.loads(Path(base + ".cdx.json").read_text())
        spdx = json.loads(Path(base + ".spdx.json").read_text())
        for label, items, version in [("cdx", cdx["components"], "version"),
                                      ("spdx", spdx["packages"], "versionInfo")]:
            actual = {(item.get("name"), item.get(version)) for item in items
                      if re.search(r'arch=(arm64|all)(&|")', json.dumps(item))}
            require(actual == set(installed.items()), f"{label}: {actual ^ set(installed.items())}")
    return installed


def extract_tree(root, source, work):
    # Run debugfs from a private directory. Its command language does not
    # quote arbitrary host paths, so use a fixed relative destination.
    result = subprocess.run(["debugfs", "-R", f"rdump {source} .", root],
                            cwd=work, check=True, stderr=subprocess.PIPE, text=True,
                            env={**os.environ, "LC_ALL": "C"})
    # Unprivileged rdump cannot restore root ownership. The temporary files
    # belong to the tester. Surface all other extraction errors.
    for line in result.stderr.splitlines():
        if line.startswith("debugfs ") or " while changing ownership of " in line:
            continue
        require(not line.strip(), line)


def extract_libraries(root, work, full):
    if full:
        (work / "usr").mkdir()
        extract_tree(root, "/usr/lib", work / "usr")
        return work / "usr/lib/aarch64-linux-gnu"
    extract_tree(root, "/usr/lib/aarch64-linux-gnu", work)
    return work / "aarch64-linux-gnu"


def check_development_policy(root, installed):
    docker = json.loads(inspect(root, "cat /etc/docker/daemon.json"))
    require(docker.get("live-restore") is True and docker.get("log-driver") == "json-file"
            and docker.get("log-opts") == {"max-size": "50m", "max-file": "3"}, "Docker log and restore policy")
    if "minicore-network" in installed:
        link = inspect(root, "cat /usr/lib/systemd/network/60-minicore-wired.link").splitlines()
        require(b"Driver=r8152" in link and b"MACAddressPolicy=persistent" in link
                and b"NamePolicy=keep" in link and
                b"Path=platform-fc880000.usb-usb-0:1.3:1.0 platform-fc880000.usb-usb-0:1.4:1.0" in link,
                "MiniCore Ethernet link policy")
    if "minicore-realtime-io" in installed:
        require("roboforge-cm5-imu" in installed, "MiniCore IO needs I2C5")
        can = inspect(root, "cat /usr/lib/systemd/system/minicore-can@.service")
        imu = inspect(root, "cat /usr/lib/systemd/system/minicore-imu.service")
        require(b"bitrate 1000000 sample-point 0.746" in can and b"minicore-irq %i 0 50" in can,
                "MiniCore CAN policy")
        require(b"fead0000.i2c 6 90" in imu and b"inv_icm45600 6 90" in imu, "MiniCore IMU policy")
    if "telemetry-agent" in installed:
        unit = "/etc/systemd/system/multi-user.target.wants/telemetry-agent.service"
        require(b"Type: symlink" in inspect(root, "stat " + unit), "telemetry agent not enabled")


def check_cpu_policy(root, installed, config, menu, machine):
    package = "roboforge-rk3576-realtime" if machine == YR7635 else "roboforge-cm5-realtime"
    selected = {"roboforge-rk3576-realtime", "roboforge-cm5-realtime"}.intersection(installed)
    if not selected:
        check_shared_cpus(menu)
        return
    require(selected == {package}, "wrong CPU policy package")
    for symbol in ("NO_HZ_FULL", "RCU_NOCB_CPU", "CPU_ISOLATION", "CPUSETS"):
        require(f"CONFIG_{symbol}=y" in config.splitlines(), symbol)
    for path, value in (
            ("etc/systemd/system.conf.d/60-roboforge.conf", "CPUAffinity=0-5"),
            ("etc/systemd/system/roboforgert.slice", "AllowedCPUs=6-7"),
            ("etc/tmpfiles.d/60-roboforge-cpu.conf", "workqueue/cpumask - - - - 3f")):
        require(value.encode() in inspect(root, "cat /" + path), path)
    for name in ("system", "machine", "user"):
        path = f"/etc/systemd/system/{name}.slice.d/60-roboforge.conf"
        require(b"AllowedCPUs=0-5" in inspect(root, "cat " + path), path)
    for arg in ("nohz_full=6-7", "irqaffinity=0-5", "isolcpus=managed_irq,6-7"):
        require(arg in menu.split(), arg)
    if machine == YR7635:
        policy = inspect(root, "cat /etc/tmpfiles.d/60-roboforge-cpu.conf")
        require(b"cpufreq" not in policy and b"cpuidle" not in policy, "unexpected CPU tuning")


def check_cm5_runtime(root, installed, config):
    require("linux-firmware-realtek" in installed, "missing CM5 firmware")
    for symbol in """USB_RTL8152 RTW88_8821CU FW_LOADER_COMPRESS_ZSTD
                     CAN_ROCKCHIP_CANFD INV_ICM45600_I2C CPU_IDLE CPU_FREQ_GOV_PERFORMANCE
                     CPU_FREQ_GOV_SCHEDUTIL""".split():
        require(re.search(rf"^CONFIG_{symbol}=[ym]$", config, re.M), symbol)
    firmware = "/usr/lib/firmware/rtw88/rtw8821c_fw.bin.zst"
    require(inspect(root, "cat " + firmware).startswith(bytes.fromhex("28b52ffd")), firmware)
    print("CM5 development policy and RTL8821CU firmware passed")


def check_shared_cpus(menu):
    for arg in menu.split():
        require(not arg.startswith(("nohz_full=", "irqaffinity=", "isolcpus=")),
                "unexpected CPU partition in shared mode")


def robot_smoke(root, work, libs, installed, config, menu, user, info, machine):
    """Check development userspace and the selected machine policy."""
    required = set("""
        build-essential cmake pkg-config libopencv-dev python3-opencv python3-dev
        python3-colcon-common-extensions python3-rosdep ros-jazzy-ros-base
        ros-jazzy-rclcpp ros-jazzy-rclpy ros-jazzy-ros2-control ros-jazzy-ros2-controllers
        ros-jazzy-controller-manager ros-jazzy-cv-bridge ros-jazzy-image-transport
        ros-jazzy-rmw-cyclonedds-cpp ros-jazzy-rmw-fastrtps-cpp ros-jazzy-xacro
        ros-jazzy-robot-state-publisher ros-jazzy-rosbag2
        docker.io docker-compose-v2 sudo sshd-regen-keys expand-on-first-boot
        can-utils v4l-utils iw nftables wpasupplicant systemd-timesyncd
    """.split())
    require(required <= installed.keys(), f"missing packages: {required - installed.keys()}")
    check_development_policy(root, installed)
    groups = {entry[0] for line in inspect(root, "cat /etc/group").decode().splitlines()
              if (entry := line.split(":")) and user in entry[3].split(",")}
    roles = {"video", "render", "dialout", "audio"}
    require(("docker" in groups) == info.get("docker_access", True), "Docker access mismatch")
    sudo = "NOPASSWD: ALL" if info.get("sudo", "passwordless") == "passwordless" else "ALL"
    if "roboforge-cm5-imu" in installed:
        roles.add("robot-imu")
        rule = inspect(root, "cat /usr/lib/udev/rules.d/70-cm5-imu.rules")
        for match in (b'GROUP="robot-imu"', b'KERNELS=="5-0068"', b'ATTR{name}=="icm45686"'):
            require(match in rule, "IMU udev policy")
    if "rockchip-npu-access" in installed:
        roles.add("rknpu")
    if "rkrobot-llm" in installed:
        roles.add("rkrobot-llm")
    require(roles <= groups, f"missing groups: {roles - groups}")
    for path, value in (
            ("etc/sudoers.d/90-roboforge", f"{user} ALL=(ALL:ALL) {sudo}"),
            ("etc/environment.d/50-ros2.conf", "RMW_IMPLEMENTATION=rmw_cyclonedds_cpp"),
            ("etc/profile.d/50-ros2.sh", ". /opt/ros/jazzy/setup.sh")):
        require(value.encode() in inspect(root, "cat /" + path), path)
    for unit in ("multi-user.target.wants/docker.service", "multi-user.target.wants/containerd.service",
                 "sysinit.target.wants/systemd-timesyncd.service"):
        require(b"Type: symlink" in inspect(root, "stat /etc/systemd/system/" + unit), unit)
    for symbol in """PREEMPT_RT CPUSETS MEMCG CGROUP_PIDS CGROUP_BPF BPF_SYSCALL NAMESPACES
                     PID_NS USER_NS NET_NS SECCOMP_FILTER OVERLAY_FS BRIDGE BRIDGE_NETFILTER
                     VETH NF_CONNTRACK NF_NAT NF_TABLES NFT_COMPAT NFT_MASQ NFT_CT NFT_NAT
                     NETFILTER_XT_MATCH_ADDRTYPE""".split():
        require(re.search(rf"^CONFIG_{symbol}=[ym]$", config, re.M), symbol)
    if machine != YR7635:
        check_cm5_runtime(root, installed, config)
    # Exercise the target headers, libraries and interpreter without a ROS graph.
    for source in ("/usr/include/opencv4", "/opt/ros/jazzy"):
        extract_tree(root, source, work)
    ros = work / "jazzy"
    paths = [ros / "lib", ros / "lib/aarch64-linux-gnu", libs / "blas", libs / "lapack", libs, libs.parent]
    libpath = os.pathsep.join(map(str, paths))
    loader = ["qemu-aarch64-static", libs / "ld-linux-aarch64.so.1", "--inhibit-cache",
              "--library-path", libpath]
    env = dict(PATH=os.environ["PATH"], HOME=str(work), LC_ALL="C", AMENT_PREFIX_PATH=str(ros),
               RMW_IMPLEMENTATION="rmw_cyclonedds_cpp", PYTHONHOME=str(work / "usr"),
               PYTHONPATH=os.pathsep.join(map(str, [work / "usr/lib/python3/dist-packages",
                                                     ros / "lib/python3.12/site-packages",
                                                     ros / "local/lib/python3.12/dist-packages"])))
    include = ["-I" + str(p) for p in (ros / "include").iterdir() if p.is_dir()]
    # Link the three target libraries directly. A global -L would also select
    # the target libc linker scripts, which use absolute paths inside the Wic.
    subprocess.run(["aarch64-linux-gnu-g++", "-std=c++17", "-Iopencv4", "-Ijazzy/include",
                    *include, Path(__file__).resolve().with_name("robot.cpp"), "-o", "robot",
                    "-Wl,--allow-shlib-undefined",
                    ros / "lib/librclcpp.so", libs / "libopencv_core.so", libs / "libopencv_imgproc.so"],
                   cwd=work, check=True, timeout=90)
    subprocess.run([*loader, "./robot"], cwd=work, check=True, env=env, timeout=45)
    python = work / "python3.12"
    python.write_bytes(inspect(root, "cat /usr/bin/python3.12"))
    python.chmod(0o700)
    # Start Python through its ELF interpreter, including non-PIE executables.
    (work / "lib").mkdir()
    (work / "lib/ld-linux-aarch64.so.1").symlink_to(libs / "ld-linux-aarch64.so.1")
    subprocess.run(["qemu-aarch64-static", "-L", work, "-E", "LD_LIBRARY_PATH=" + libpath,
                    python, "-B", "-S", "-c", """
import cv2
import numpy as np
from cv_bridge import CvBridge
from rclpy.utilities import get_rmw_implementation_identifier
assert get_rmw_implementation_identifier() == 'rmw_cyclonedds_cpp'
bridge = CvBridge()
pixels = np.array([[0, 155]], dtype=np.uint8)
msg = bridge.cv2_to_imgmsg(pixels, encoding='mono8')
assert np.array_equal(bridge.imgmsg_to_cv2(msg), pixels)
print('Python: rclpy, Cyclone DDS and cv_bridge round trip with OpenCV', cv2.__version__)
"""], cwd=work, check=True, env=env, timeout=90)


def network_smoke(root, work, libs):
    """Run the target Netplan generator against an isolated copy of its YAML."""
    path = work / "etc/netplan/01-roboforge.yaml"
    path.parent.mkdir(parents=True)
    path.write_bytes(inspect(root, "cat /etc/netplan/01-roboforge.yaml"))
    path.chmod(0o600)
    exe = work / "generate"
    exe.write_bytes(inspect(root, "cat /usr/libexec/netplan/generate"))
    exe.chmod(0o700)
    subprocess.run(["qemu-aarch64-static", libs / "ld-linux-aarch64.so.1", "--inhibit-cache",
                    "--library-path", libs, exe, "--root-dir", work], check=True,
                   cwd=work, timeout=30, env=dict(PATH=os.environ["PATH"], HOME=str(work), LC_ALL="C"))
    override = work / "run/NetworkManager/conf.d/10-globally-managed-devices.conf"
    require(override.is_file() and not override.read_bytes(), "Ethernet remains unmanaged")
    dns = inspect(root, "cat /etc/NetworkManager/conf.d/90-roboforge.conf").splitlines()
    require(b"dns=default" in dns and b"rc-manager=file" in dns, "NetworkManager DNS")
    print("ARM64 Netplan generated the NetworkManager override, direct DNS configured")


def vision_smoke(work, libs):
    """Run the selected trusted image's libraries with an ARM64 user emulator."""
    plugins = libs / "gstreamer-1.0"
    bridge = plugins / "libgstrockchipmpp.so"
    info = subprocess.check_output(["readelf", "-hd", bridge], text=True)
    require("AArch64" in info and "librockchip_mpp.so" in info and "librga.so" in info,
            "wrong Rockchip plugin architecture or dependencies")
    probe = work / "vision"
    subprocess.run(["aarch64-linux-gnu-gcc", "-std=c11", "-Wall", "-Werror",
                    Path(__file__).with_name("vision.c"), "-ldl", "-o", probe], check=True)
    env = {"PATH": os.environ["PATH"], "HOME": str(work), "LC_ALL": "C",
           "GST_PLUGIN_SYSTEM_PATH_1_0": "", "GST_PLUGIN_PATH_1_0": "",
           "GST_REGISTRY_1_0": str(work / "registry.bin"), "GST_REGISTRY_FORK": "no"}
    # Absolute /etc/alternatives links in the image cannot resolve on a
    # foreign host. Point the guest loader at its own provider directories.
    libpath = ":".join(map(str, [libs / "blas", libs / "lapack", libs]))
    subprocess.run(["qemu-aarch64-static", libs / "ld-linux-aarch64.so.1",
                    "--inhibit-cache", "--library-path", libpath, probe],
                   cwd=plugins, env=env, check=True, timeout=60)


def inference_smoke(root, work, installed, libs, board):
    """Load the trusted image's actual ARM64 services without using host models."""
    dt = work / "dt/sys/firmware/devicetree/base"
    dt.mkdir(parents=True)
    values = subprocess.check_output(["fdtget", "-t", "bx", board, "/", "compatible"]).split()
    (dt / "compatible").write_bytes(bytes(int(v, 16) for v in values))
    loader = ["qemu-aarch64-static", "-L", work / "dt", "-E", "LD_BIND_NOW=1",
              libs / "ld-linux-aarch64.so.1", "--inhibit-cache", "--library-path", libs]
    env = dict(PATH=os.environ["PATH"], HOME=str(work), LC_ALL="C",
               GST_PLUGIN_SYSTEM_PATH_1_0="", GST_PLUGIN_PATH_1_0="")
    for pkg in ("rockchip-npu-access", "rockchip-rknn-runtime", "rockchip-rkllm"):
        require(pkg in installed, "missing " + pkg)
    require(b"rknpu:" in inspect(root, "cat /etc/group"), "missing rknpu group")
    rules = inspect(root, "cat /usr/lib/udev/rules.d/99-rkrobot-npu.rules")
    require(b'GROUP="rknpu"' in rules, "missing NPU permissions")

    def dump(path, name):
        subprocess.run(["debugfs", "-R", f"dump {path} {name}", root], check=True,
                       cwd=work, stderr=subprocess.DEVNULL)
        dest = work / name
        require(dest.is_file() and dest.stat().st_size, "missing " + path)
        return dest

    for app, exe, kind, payload in (
            ("rkrobot-yolo", "/usr/bin/rkrobot-yolo", "yolo", "model.rknn"),
            ("rkrobot-llm", "/opt/rkrobot-llm/bin/rkrobot-llm", "llm", "model.rkllm")):
        require(app in installed, "missing " + app)
        unit = app + ".service"
        service = inspect(root, "cat /usr/lib/systemd/system/" + unit)
        require(b"rknpu" in service and exe.encode() in service, "incorrect " + unit)
        link = "/etc/systemd/system/multi-user.target.wants/" + unit
        require(not inspect(root, "stat " + link), "unexpected autostart: " + unit)
        program = dump(exe, app)
        config = dump("/etc/" + app + "/config.yaml", app + ".yaml")
        result = subprocess.check_output([*loader, "--list", program], env=env, timeout=30)
        require(b"not found" not in result, "unresolved library: " + app)
        if app == "rkrobot-yolo":
            require(b"librkrobot-camera-api" not in result, "hard CamIO linkage in YOLO")
            subprocess.run([*loader, program, "--config", config, "--print-config"],
                           env=env, check=True, timeout=30, stdout=subprocess.DEVNULL)
        print(app, installed[app], "service disabled, dependencies resolved")
        source = "/usr/share/roboforge/models/" + kind + "/"
        if app + "-model" not in installed:
            for name in ("manifest.json", payload):
                require(not inspect(root, "stat " + source + name), "unpackaged model: " + name)
            print(app, "no bundled model")
        else:
            (work / kind).mkdir()
            for name in ("manifest.json", payload):
                dump(source + name, kind + "/" + name)
            subprocess.run([*loader, program, "--check", "--config", config,
                            "--model-dir", work / kind], env=env, timeout=300, check=True)


def check_host_identity(root, expected):
    # Inspect only public data and file metadata. Never extract a host private key.
    names = set(re.findall(rb"/(ssh_host_[^/]+)/", inspect(root, "ls -p /etc/ssh")))
    if expected is None:
        require(not names, "embedded SSH host keys")
        require(not inspect(root, "stat /etc/systemd/system/sshd-regen-keys.service.d/70-device.conf"),
                "first boot host generation disabled")
        unit = inspect(root, "cat /usr/lib/systemd/system/sshd-regen-keys.service")
        require(b"ExecStart=/usr/bin/ssh-keygen -A" in unit.splitlines(), "missing host generation")
        return
    require(expected.suffix == ".pub" and not expected.is_symlink(), "expected a host public key")
    name = b"ssh_host_ed25519_key"
    require(names == {name, name + b".pub"}, "unexpected SSH host key inventory")
    attrs = inspect(root, "stat /etc/ssh/ssh_host_ed25519_key")
    require(b"Type: regular" in attrs and re.search(rb"Mode:\s+0600\b", attrs)
            and re.search(rb"User:\s+0\s+Group:\s+0\b", attrs), "host key permissions")
    pub = inspect(root, "cat /etc/ssh/ssh_host_ed25519_key.pub").split()
    require(len(pub) >= 2 and pub[0] == b"ssh-ed25519" and pub[:2] == expected.read_bytes().split()[:2],
            "SSH host public key mismatch")
    policy = inspect(root, "cat /etc/ssh/sshd_config.d/10-roboforge.conf")
    require(b"HostKey /etc/ssh/ssh_host_ed25519_key" in policy.splitlines(), "host key selection")
    dropin = inspect(root, "cat /etc/systemd/system/sshd-regen-keys.service.d/70-device.conf")
    require(b"ExecStart=/usr/bin/test -s /etc/ssh/ssh_host_ed25519_key" in dropin,
            "provisioned host key policy")


def check_login(root, user, public):
    require(re.fullmatch("[a-z][a-z0-9_]{0,30}", user) and user != "root", "maintenance user")
    require(public.suffix == ".pub" and not public.is_symlink(), "expected a login public key")
    key = public.read_bytes().split()[:2]
    keys = inspect(root, "cat /etc/ssh/authorized_keys/" + user).splitlines()
    require(len(key) == 2 and key[0] in (b"ssh-ed25519", b"ssh-rsa")
            and any(line.split()[:2] == key for line in keys), "login public key mismatch")


def check_wifi_powersave(root, policy):
    path = "/etc/NetworkManager/conf.d/zz-roboforge-wifi.conf"
    if policy == "":
        require(not inspect(root, "stat " + path), "unexpected Wi-Fi power override")
        return
    require(policy in ("2", "3"), "invalid Wi-Fi power policy")
    require(inspect(root, "cat " + path) == f"[connection]\nwifi.powersave={policy}\n".encode(),
            "Wi-Fi power policy mismatch")


def check_access(root, installed, user, public):
    require(re.fullmatch("[a-z][a-z0-9_]{0,30}", user) and user != "root", "maintenance user")
    require({"sshd-regen-keys", "network-manager", "nm-network-access", "proxy-manager",
             "avahi-daemon", "libnss-mdns"} <= installed.keys(), "maintenance packages")
    for unit in ("nm-network-config", "nm-network-access"):
        require(b"Type: symlink" in inspect(root,
                f"stat /etc/systemd/system/multi-user.target.wants/{unit}.service"), unit)
    require(b"Type: regular" in inspect(root, "stat /usr/lib/nm-network-access/defaults.yaml"),
            "network defaults")
    for path in ("/usr/bin/proxy-manager", "/etc/profile.d/proxy-manager.sh",
                 "/usr/share/rkrobot/proxy-shell.sh", "/etc/proxy-manager/proxy-manager.conf"):
        require(b"Type: regular" in inspect(root, "stat " + path), path)
    require(any(line.startswith(user.encode() + b":") for line in
                inspect(root, "cat /etc/passwd").splitlines()), "missing account")
    check_login(root, user, public)
    attrs = inspect(root, "stat /etc/nm-network-access/conf.d/90-site.yaml")
    require(b"Type: regular" in attrs and re.search(rb"Mode:\s+0600\b", attrs)
            and re.search(rb"User:\s+0\s+Group:\s+0\b", attrs), "network site configuration permissions")


def check_gpu_kernel(config, driver, modules):
    other = "PANTHOR" if driver == "panfrost" else "PANFROST"
    require(f"CONFIG_DRM_{driver.upper()}=m" in config.splitlines(), "missing " + driver + " module")
    require(not re.search(rf"^CONFIG_(DRM_{other}|MALI400|MALI_MIDGARD|MALI_BIFROST)=[ym]$", config, re.M),
            "conflicting GPU drivers")
    require(re.search(rf"^\S*/{driver}\.ko(?:\.(?:xz|gz|zst))?:", modules.decode(), re.M), "GPU module index")


def check_gpu(root, installed, metadata, machine, config, modules):
    firmware = "rockchip-gpu-firmware" in installed
    # Early CM5 deliveries only identified GPU selection through the firmware.
    driver = metadata.get("gpu_driver", metadata.get("gpu_stack", "panthor" if firmware else None))
    require(metadata.get("gpu_stack", driver) == driver, "conflicting GPU metadata")
    require(firmware == (driver == "panthor"), "GPU firmware mismatch")
    if driver is None:
        return
    expected = "panfrost" if machine == YR7635 else "panthor"
    require(driver == expected, "GPU driver mismatch")
    check_gpu_kernel(config, driver, modules)
    require({"libgl1-mesa-dri", "libegl-mesa0", "libgbm1"} <= set(installed), "missing Mesa packages")
    entry = inspect(root, f"stat /usr/lib/aarch64-linux-gnu/dri/{driver}_dri.so")
    require(b"Type: symlink" in entry or b"Type: regular" in entry, "missing Mesa DRI entry")
    print("Mesa DRM driver in image:", driver)
    if firmware:
        for name, sha in (
            ("/usr/lib/firmware/arm/mali/arch10.8/mali_csffw.bin",
             "43c3c36b914c031d88ae152fd89019d8f99ad41d9879fb5ab7496ed13f7b378b"),
            ("/usr/share/doc/rockchip-gpu-firmware/copyright",
             "ebedc86d1767186a66dcb59ce8dcb97c5fd9ac10de2adaacad226714e4712f6d"),
        ):
            require(hashlib.sha256(inspect(root, "cat " + name)).hexdigest() == sha, name)


def check_session(root, menu, installed, mode, user, host_public):
    managers = {"xfce4": "lightdm", "gnome": "gdm3"}
    manager = managers.get(mode)
    expected = {manager} if manager else set()
    require(set(installed) & {"lightdm", "gdm3"} == expected, "display manager mismatch")
    target = "graphical.target" if manager else "multi-user.target"
    require(target.encode() in inspect(root, "stat /etc/systemd/system/default.target"), target)
    require(not set(installed).intersection({"snapd", "cups", "cups-browsed", "cups-daemon"}),
            "unexpected printing or Snap service")
    for name, pkg in [("xfce4", "xfce4-session"), ("gnome", "gnome-shell")]:
        require((pkg in installed) == (mode == name), "unexpected session selection: " + pkg)
    if mode != "none":
        require("console=tty0 console=ttyFIQ0," in menu, "expected local and serial consoles")
    if manager:
        require((manager + ".service").encode() in inspect(root, "stat /etc/systemd/system/display-manager.service"),
                "inactive display manager")
        require(inspect(root, "cat /etc/X11/default-display-manager").strip() ==
                ("/usr/sbin/" + manager).encode(), "display manager selection")
        session = "xfce" if mode == "xfce4" else "gnome-xorg"
        require(b"[Desktop Entry]" in inspect(root, f"cat /usr/share/xsessions/{session}.desktop"), session)
        conf = ("/etc/lightdm/lightdm.conf.d/60-roboforge.conf" if mode == "xfce4"
                else "/etc/gdm3/custom.conf")
        settings = inspect(root, "cat " + conf).decode().splitlines()
        require(("user-session=xfce" if mode == "xfce4" else "WaylandEnable=false") in settings, conf)
        if mode == "gnome":
            unit = "/etc/systemd/user/org.gnome.SettingsDaemon.PrintNotifications.target"
            require(b"/dev/null" in inspect(root, "stat " + unit), "GNOME printer notifications")
            require("DefaultSession=gnome-xorg.desktop" in settings, "GNOME Xorg selection")
            defaults = inspect(root, "cat /usr/share/glib-2.0/schemas/99_roboforge.gschema.override")
            require(b"enable-animations=false" in defaults.splitlines(), "GNOME debug defaults")
        require({"xserver-xorg-core", "xserver-xorg-input-libinput"} <= installed.keys(), "Xorg input")
        if user:
            key = "autologin-user" if mode == "xfce4" else "AutomaticLogin"
            require(key + "=" + user in settings, "autologin")
    if user:
        entries = inspect(root, "cat /etc/passwd").decode().splitlines()
        require(any(line.startswith(user + ":") and line.endswith(f":/home/{user}:/bin/bash")
                    and int(line.split(":")[2]) >= 1000 for line in entries), "login account")
        if mode == "cli":
            conf = "/etc/systemd/system/getty@tty1.service.d/60-roboforge.conf"
            require(("--autologin " + user).encode() in inspect(root, "cat " + conf), conf)
    if "sshd-regen-keys" in installed or host_public:
        require("sshd-regen-keys" in installed, "SSH service missing")
        check_host_identity(root, host_public)
        policy = inspect(root, "cat /etc/ssh/sshd_config.d/10-roboforge.conf").splitlines()
        for line in [b"PermitRootLogin no", b"KbdInteractiveAuthentication no"]:
            require(line in policy, "SSH policy")
    for pkg, unit in (("sshd-regen-keys", "sysinit.target.wants/sshd-regen-keys.service"),
                      ("sshd-regen-keys", "sockets.target.wants/ssh.socket"),
                      ("network-manager", "multi-user.target.wants/NetworkManager.service"),
                      ("expand-on-first-boot", "sysinit.target.wants/expand-on-first-boot.service")):
        if pkg in installed:
            require(b"Type: symlink" in inspect(root, "stat /etc/systemd/system/" + unit), unit)
    if "expand-on-first-boot" in installed:
        guard = "/etc/systemd/system/expand-on-first-boot.service.d/root-only.conf"
        require(b"ExecCondition=" in inspect(root, "cat " + guard), guard)
    print("Session:", mode, target)


def check_kernel(rel, config, expected, family):
    require(re.fullmatch(rf"\d+\.\d+\.\d+-rf-{re.escape(family)}-(rt|standard)", rel), "kernel family")
    profile = rel.rsplit("-", 1)[1]
    require(not expected or rel == expected, "kernel metadata mismatch")
    require(("CONFIG_PREEMPT_RT=y" in config.splitlines()) == (profile == "rt"), "preemption mismatch")
    return profile


def check_no_autostart(root, name):
    require(not inspect(root, f"stat /etc/systemd/system/multi-user.target.wants/{name}.service"),
            "unexpected autostart: " + name)


def check_product(root, installed, info, desktop, profile):
    require(inspect(root, "cat /etc/machine-id").strip() == b"uninitialized"
            and not inspect(root, "stat /var/lib/dbus/machine-id"), "preconfigured machine identity")
    if info.get("ssh_host_mode"):
        require("sshd-regen-keys" in installed, "missing SSH service")
        modes = {"firstboot", "provisioned"}
        if "bmap_sha256" not in info:
            modes.add("build")  # Legacy delivery only.
        require(info["ssh_host_mode"] in modes, "unknown SSH host policy")
    # New deliveries declare the resolved package set, including site selections.
    requested = info.get("requested_packages")
    if requested is not None:
        require(isinstance(requested, list) and requested and all(isinstance(p, str) for p in requested),
                "invalid package requirements")
        missing = set(requested) - set(installed)
        require(not missing, f"missing product packages: {sorted(missing)}")
        for package in ("rkrobot-yolo-model", "rkrobot-llm-model", "telemetry-receiver",
                        "rk-camio-full", "rockchip-rknn-lite2", "roboforge-cm5-realtime", "roboforge-rk3576-realtime",
                        "rockchip-gpu-firmware", "gstreamer1.0-rockchip1", "rkrobot-yolo", "rkrobot-llm"):
            require(package not in installed or package in requested, "unexpected package: " + package)
        if "docker.io" in requested:
            check_development_policy(root, installed)
            for unit in ("docker", "containerd"):
                path = f"/etc/systemd/system/multi-user.target.wants/{unit}.service"
                require((b"Type: symlink" in inspect(root, "stat " + path)) == info["docker_autostart"],
                        "autostart mismatch: " + unit)
        if not info.get("foxglove_service"):
            check_no_autostart(root, "foxglove-bridge")
        for service in ("rkrobot-yolo", "rkrobot-llm"):
            check_no_autostart(root, service)
        return

    # Before H1, the shared snapshots used generated login keys and fixed module sets.
    modules = set(info.get("modules", {}))
    if not {"nm-network-access", "proxy-manager"} <= modules or info.get("ssh_login_mode") != "build":
        return
    full = "telemetry-agent" in modules
    accelerated = "camio" in modules
    require(profile == "rt" and desktop == ("gnome" if full else "none"), "shared product mismatch")
    require(info.get("ssh_password"), "shared SSH policy mismatch")
    require(info.get("ssh_host_mode") == ("firstboot" if "bmap_sha256" in info else "build"),
            "shared host identity mismatch")
    common = {"sshd-regen-keys", "network-manager", "avahi-daemon", "libnss-mdns",
              "proxy-manager", "nm-network-access", "sudo", "expand-on-first-boot"}
    extra = {"ros-jazzy-ros-base", "ros-jazzy-ros2-control", "ros-jazzy-ros2-controllers",
             "ros-jazzy-rmw-zenoh-cpp", "ros-jazzy-foxglove-bridge", "libopencv-dev",
             "docker.io", "gnome-shell", "gdm3", "libgstreamer1.0-dev", "dronecan-tool",
             "python3-dronecan", "rkrobot-libcanard-dev", "telemetry-agent"}
    cm5 = {"roboforge-cm5-realtime", "rockchip-gpu-firmware", "rk-camio-full", "rkrobot-yolo",
           "rkrobot-llm", "rockchip-rknn-lite2", "gstreamer1.0-rockchip1"}
    required = common | extra if full else common
    if accelerated:
        required |= cm5
    require(required <= set(installed), f"missing product packages: {sorted(required - set(installed))}")
    forbidden = {"rkrobot-yolo-model", "rkrobot-llm-model", "telemetry-receiver"}
    if not accelerated:
        forbidden.update(cm5)
    if not full:
        forbidden.update(extra)
        forbidden.update(p for p in installed if p.startswith(("ros-jazzy-", "rk-camio", "rockchip-rknn",
                                                               "rockchip-rkaiq", "rockchip-rkllm")))
    require(not forbidden.intersection(installed), "unexpected product packages")
    for unit in ("rkrobot-yolo.service", "rkrobot-llm.service", "foxglove-bridge.service"):
        require(not inspect(root, "stat /etc/systemd/system/multi-user.target.wants/" + unit),
                "unexpected autostart: " + unit)
    if full:
        check_development_policy(root, installed)
        for unit in ("docker", "containerd"):
            require(b"Type: symlink" in inspect(root, f"stat /etc/systemd/system/multi-user.target.wants/{unit}.service"),
                    "missing autostart: " + unit)


def check_board_metadata(info, machine, mux, profile):
    tree = BOARD_TREES.get(machine, {}).get(mux)
    require(tree, "unknown board or variant")
    if info:
        require(info.get("dtb") == Path(tree).name + ".dtb", "delivery DTB mismatch")
    expected = dict(YR_CORE if machine == YR7635 else CM5, bsp_variant=mux, kernel_profile=profile)
    if machine == YR7635:
        expected["boot_policy"] = "emmc"
        if info.get("model_platform") is not None:
            expected["model_platform"] = "rk3576"
    # Older CM5 deliveries predate these fields. Reject partial new records.
    if (machine == YR7635 and info) or expected.keys() & info.keys():
        for key, value in expected.items():
            require(key in info and info[key] == value, "delivery mismatch: " + key)


def check_media_access(root):
    rules = inspect(root, "cat /usr/lib/udev/rules.d/70-rkrobot-media.rules")
    active = {line.strip() for line in rules.splitlines() if line.strip() and not line.lstrip().startswith(b"#")}
    devices = (("mpp_class", "mpp_service"), ("misc", "rga"),
               ("dma_heap", "system"), ("dma_heap", "system-uncached"))
    expected = {f'SUBSYSTEM=="{sub}", KERNEL=="{name}", GROUP="video", MODE="0660"'.encode()
                for sub, name in devices}
    require(active == expected, "unexpected CamIO media permissions")


def check_camio_full(installed, machine):
    if "rk-camio-full" not in installed:
        return
    csi, runtime = ("rk-camio-csi-isp39", "rockchip-rkaiq-isp39-runtime") if machine == YR7635 else (
        "rk-camio-csi-isp30", "rockchip-rkaiq-runtime")
    providers = {p for p in installed if p.startswith("rk-camio-csi-") or
                 (p.startswith("rockchip-rkaiq-") and p.endswith("-runtime"))}
    require(providers == {csi, runtime}, "wrong CSI or AIQ provider")
    required = {"rk-camio", "rk-camio-preview", "rk-camio-rga", "rkrobot-scam-source",
                "gstreamer1.0-rkrobot-unixfd", "librkrobot-camera-api3", "gstreamer1.0-plugins-bad"}
    require(required <= set(installed), "incomplete CamIO Full dependencies")
    require(installed[csi] == installed["rk-camio-full"], "CSI version mismatch")
    require(re.match(r"6\.33\.0(?:[+-]|$)", installed[runtime]), "AIQ version mismatch")
    if machine == YR7635:
        require(installed.get("linux-image-6.12.69-rf-rk3576-rt") == "6.12.69+rfr11",
                "unqualified RK3576 RGA kernel")
        require(subprocess.run(["dpkg", "--compare-versions", installed["rk-camio-rga"], "ge", "0.6.8"]).returncode == 0,
                "CamIO RGA lacks automatic core selection")


def check_yr7635_packages(root, installed, metadata, config):
    requested = set(metadata.get("requested_packages", []))
    npu = {"rockchip-npu-access", "rockchip-rknn-runtime", "rockchip-rknn-dev", "rockchip-rknn-lite2",
           "rockchip-rkllm", "rockchip-rkllm-dev"}
    selected = npu.intersection(installed)
    require(selected == npu.intersection(requested), "unexpected NPU packages")
    if selected:
        require("rockchip-npu-access" in selected and metadata.get("model_platform") == "rk3576",
                "wrong NPU access or model platform")
        for key in ("ROCKCHIP_RKNPU", "ROCKCHIP_RKNPU_DRM_GEM", "ROCKCHIP_IOMMU", "DMA_SHARED_BUFFER"):
            require(f"CONFIG_{key}=y" in config.splitlines(), key)
        require(b"rknpu:" in inspect(root, "cat /etc/group"), "missing rknpu group")
        rules = inspect(root, "cat /usr/lib/udev/rules.d/99-rkrobot-npu.rules")
        require(rules.count(b'DRIVERS=="RKNPU", GROUP="rknpu", MODE="0660"') == 2, "NPU permissions")
    media = {"librockchip-mpp1", "rockchip-rga-runtime", "rockchip-rga-dev", "gstreamer1.0-rockchip1"}
    require(media.intersection(installed) == media.intersection(requested), "unexpected media packages")
    if "librockchip-mpp1" in installed:
        for key in ("ROCKCHIP_MPP_SERVICE", "ROCKCHIP_MPP_RKVENC2", "ROCKCHIP_MPP_RKVDEC2",
                    "ROCKCHIP_IOMMU"):
            require(f"CONFIG_{key}=y" in config.splitlines(), "missing MPP support: " + key)
    if "rockchip-rga-runtime" in installed or "rk-camio-rga" in installed:
        for key in ("ROCKCHIP_MULTI_RGA", "ROCKCHIP_IOMMU", "DMA_SHARED_BUFFER"):
            require(f"CONFIG_{key}=y" in config.splitlines(), "missing RGA support: " + key)
    if "gstreamer1.0-rockchip1" in installed:
        require({"librockchip-mpp1", "rockchip-rga-runtime"} <= set(installed), "incomplete media bridge")
    apps = {"rkrobot-yolo", "rkrobot-llm"}
    require(apps.intersection(installed) == apps.intersection(requested), "unexpected inference package")
    if "rkrobot-yolo" in installed:
        require({"rockchip-rknn-runtime", "rockchip-rga-runtime"} <= set(installed), "missing YOLO runtime")
    if "rkrobot-llm" in installed:
        require("rockchip-rkllm" in installed, "missing LLM runtime")
    camera = {"rk-camio", "rk-camio-preview", "rkrobot-scam-source", "rkrobot-camera-dev"}
    expected = camera.intersection(requested)
    if "rk-camio-full" in requested:
        camera.update({"rk-camio-full", "rk-camio-rga", "rk-camio-csi-isp39", "rockchip-rkaiq-isp39-runtime"})
        expected.update(camera - {"rkrobot-camera-dev"})
        require("gstreamer1.0-rockchip1" in installed, "missing SCAM media bridge")
        # The ISP39 backend can ship before the carrier has a selected sensor.
        for key in ("MEDIA_CONTROLLER", "VIDEO_V4L2_SUBDEV_API", "PHY_ROCKCHIP_CSI2_DPHY",
                    "PHY_ROCKCHIP_SAMSUNG_DCPHY", "VIDEO_ROCKCHIP_CIF", "VIDEO_ROCKCHIP_ISP",
                    "VIDEO_ROCKCHIP_ISP_VERSION_V39", "VIDEO_ROCKCHIP_VPSS", "VIDEO_ROCKCHIP_VPSS_V10"):
            require(f"CONFIG_{key}=y" in config.splitlines(), "missing CSI support: " + key)
    require(camera.intersection(installed) == expected, "unexpected camera package")
    if {"rk-camio", "rk-camio-preview"}.intersection(installed):
        require("gstreamer1.0-rkrobot-unixfd" in installed, "missing CamIO UnixFD")
    if "rkrobot-camera-dev" in installed:
        require("librkrobot-camera-api3" in installed, "missing Camera API")
    reject = ("rkrobot-yolo", "rkrobot-llm", "roboforge-cm5-", "rk-camio", "rockchip-rk", "camera-iq-",
              "rockchip-rga", "rockchip-npu", "rockchip-gpu", "librockchip-mpp", "gstreamer1.0-rockchip")
    extra = set(installed) - selected - media - camera - apps
    require(not any(p.startswith(reject) for p in extra), "unexpected accelerator or CM5 package")


def check_yr7635_initrd(config, entries):
    # The minimal eMMC root must not rely on modules absent from the initrd.
    for symbol in ("BLK_DEV_INITRD", "EFI_PARTITION", "I2C_RK3X", "MFD_RK806_I2C",
                   "REGULATOR_RK806", "ROCKCHIP_IODOMAIN", "MMC_BLOCK",
                   "MMC_SDHCI_OF_DWCMSHC", "EXT4_FS"):
        require(f"CONFIG_{symbol}=y" in config.splitlines(), "missing built-in " + symbol)
    for entry in ("scripts/local", "scripts/init-top/udev", "usr/sbin/wait-for-root",
                  "usr/lib/udev/rules.d/60-persistent-storage.rules"):
        require(entry in entries, "missing initramfs file " + entry)


def check_yr7635_hdmi_kernel(config):
    for key in ("DRM_ROCKCHIP", "ROCKCHIP_VOP2", "ROCKCHIP_IOMMU",
                "ROCKCHIP_DW_HDMI_QP", "PHY_ROCKCHIP_SAMSUNG_HDPTX"):
        require(f"CONFIG_{key}=y" in config.splitlines(), "missing HDMI support: " + key)


def check_yr7635_devices(board, installed, gpu_driver, *, hdmi=False):
    def prop(node, key):
        return subprocess.check_output(["fdtget", board, node, key], text=True).strip()

    def enabled(name):
        node = prop("/__symbols__", name)
        require(prop(node, "status") == "okay", "disabled DT node: " + name)
        return node

    def with_mmu(name):
        node = enabled(name)
        require(prop(node, "iommus") == prop(enabled(name + "_mmu"), "phandle"),
                "wrong IOMMU: " + name)
        return node

    require(prop("/", "compatible").split()[0] == "yulong,yr7635-main-v20", "YR7635 DTB")
    require(prop("/aliases", "mmc0") == prop("/__symbols__", "sdhci"), "eMMC alias")
    require(prop("/fiq-debugger", "status") == "okay" and
            prop("/fiq-debugger", "rockchip,serial-id") == "0", "FIQ console")
    for name in ("sdhci", "i2c1", "tsadc", "uart0", "sdmmc", "ufs", "gmac0", "gmac1", "can1",
                 "i2c6", "i2c9", "csi2_dcphy0", "csi2_dphy3", "mipi0_csi2", "mipi3_csi2",
                 "rkcif", "rkisp", "rkvpss"):
        expected = "okay" if name in ("sdhci", "i2c1", "tsadc") else "disabled"
        require(prop(prop("/__symbols__", name), "status") == expected, "unexpected DT status: " + name)
    if hdmi:
        vop = with_mmu("vop")
        enabled("vp0")
        output = prop("/__symbols__", "vp0_out_hdmi")
        endpoint = enabled("hdmi_in_vp0")
        tx = enabled("hdmi")
        require(prop(vop, "vop-supply") == prop(prop("/__symbols__", "vdd_logic_s0"), "phandle"),
                "wrong VOP supply")
        require(prop(enabled("route_hdmi"), "connect") == prop(output, "phandle")
                and prop(output, "remote-endpoint") == prop(endpoint, "phandle")
                and prop(endpoint, "remote-endpoint") == prop(output, "phandle"), "wrong HDMI route")
        require(prop(tx, "phys") == prop(enabled("hdptxphy"), "phandle"), "wrong HDMI PHY")
        gpio4 = prop("/__symbols__", "gpio4")
        require(prop(tx, "enable-gpios") == prop(gpio4, "phandle") + " 22 0", "wrong TMDS switch")
    if gpu_driver == "panfrost":
        gpu = enabled("gpu")
        supply = prop("/__symbols__", "vdd_gpu_s0")
        require(prop(gpu, "mali-supply") == prop(supply, "phandle")
                and prop(gpu, "interrupt-names") == "job mmu gpu", "invalid Panfrost device")
    if "rockchip-rknn-runtime" in installed or "rockchip-rkllm" in installed:
        npu = with_mmu("rknpu")
        supply = prop("/__symbols__", "vdd_npu_s0")
        require(prop(npu, "rknpu-supply") == prop(supply, "phandle")
                and prop(npu, "interrupt-names") == "npu0_irq npu1_irq", "invalid RKNPU device")
    if "librockchip-mpp1" in installed:
        service = prop(enabled("mpp_srv"), "phandle")
        ccu = prop(enabled("rkvenc_ccu"), "phandle")
        for name in ("rkvenc0", "rkvenc1", "rkvdec"):
            node = with_mmu(name)
            require(prop(node, "rockchip,srv") == service, "wrong MPP service: " + name)
            if name != "rkvdec":
                require(prop(node, "rockchip,ccu") == ccu, "wrong encoder CCU: " + name)
    if "rockchip-rga-runtime" in installed or "rk-camio-rga" in installed:
        for name in ("rga2_core0", "rga2_core1"):
            with_mmu(name)


def check_cm5_devices(board, mux, installed, desktop, config):
    if desktop != "none":
        for symbol in ("VT", "VT_CONSOLE", "DRM_FBDEV_EMULATION", "FRAMEBUFFER_CONSOLE",
                       "HID_GENERIC", "USB_HID", "INPUT_EVDEV", "DRM_ROCKCHIP"):
            require(re.search(rf"^CONFIG_{symbol}=[ym]$", config, re.M), symbol)
    require(("roboforge-cm5-imu" in installed) == (mux == "i2c5"), "IMU package/DTB mismatch")
    devices = ["vop", "hdmi0", "route_hdmi0"] if desktop != "none" else []
    devices.extend(["sdhci", "sdmmc"])
    if mux == "base":
        devices.append("gmac1")
    elif mux == "i2c5":
        devices.extend(["can1", "i2c5"])
    else:
        devices.append("uart1")
    if mux != "base" and "rk-camio-csi-isp30" in installed:
        require("camera-iq-ov13855" in installed, "missing MiniCore camera IQ")
        devices.extend(["ov13855_cam1", "csi2_dphy0", "mipi2_csi2", "rkisp0"])
    if "rockchip-gpu-firmware" in installed:
        devices.append("gpu")
    for label in devices:
        node = subprocess.check_output(["fdtget", board, "/__symbols__", label], text=True).strip()
        require(subprocess.check_output(["fdtget", board, node, "status"], text=True).strip() == "okay",
                "disabled DT node: " + label)
    if mux == "i2c5":
        bus = subprocess.check_output(["fdtget", board, "/__symbols__", "i2c5"], text=True).strip()
        sensor = bus + "/imu@68"
        require(subprocess.check_output(["fdtget", board, sensor, "compatible"], text=True).strip()
                == "invensense,icm45686", "I2C5 IMU")
        require(subprocess.check_output(["fdtget", "-d", "okay", board, sensor, "status"],
                                        text=True).strip() == "okay", "disabled I2C5 IMU")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("image", type=Path)
    p.add_argument("--uboot-deb", type=Path, help="required for native deploy trees")
    p.add_argument("--mdns", metavar="HOSTNAME", help="verify the configured system and Avahi name")
    p.add_argument("--ssh-password", action="store_true", help="expect SSH password login alongside keys")
    p.add_argument("--host-public-key", type=Path, help="expect this provisioned host .pub instead of first boot")
    p.add_argument("--access", nargs=2, metavar=("USER", "LOGIN.pub"), help="check init-local maintenance access")
    p.add_argument("--robot", metavar="USER", help="check trusted ARM64 development userspace and board policy")
    p.add_argument("--network", action="store_true",
                   help="run the trusted WIC's ARM64 Netplan generator in a temporary root")
    p.add_argument("--vision", action="store_true",
                   help="run OpenCV and GStreamer from a trusted vision WIC under QEMU")
    p.add_argument("--inference", action="store_true",
                   help="also check the trusted vision stack, NPU services and any bundled models")
    p.add_argument("--product", help="assert the delivery label")
    p.add_argument("--board", help="assert the selected board")
    p.add_argument("--desktop", choices=["none", "cli", "xfce4", "gnome"])
    p.add_argument("--autologin", help="expected local automatic login account")
    p.add_argument("--require", nargs="*", default=[])
    p.add_argument("--require-config", nargs="+", choices=MODULE_CONFIG_FILES, default=[],
                   help="require these site overrides in the delivery manifest and rootfs")
    args = p.parse_args()
    image = args.image
    require(image.is_file() and image.suffix == ".wic", "expected a regular Wic file")
    machine, exports, inventory, loader, info = delivery_layout(image, args.uboot_deb)
    metadata = info or {}
    yr = machine == YR7635
    require(not args.product or args.product == metadata.get("recipe"), "product metadata mismatch")
    board = metadata.get("board", machine)
    if board in PUBLIC.values():
        require(board_key(board) == machine, "board metadata mismatch")
    require(not args.board or board_key(args.board) == board_key(board), "board selection mismatch")
    desktop = metadata.get("desktop", args.desktop or "none")
    require(not args.desktop or args.desktop == desktop, "desktop metadata mismatch")
    args.desktop = desktop
    if args.ssh_password:
        require(metadata.get("ssh_password", True), "SSH password metadata mismatch")
    os.environ["LC_ALL"] = "C"
    report = subprocess.check_output(["sgdisk", "-v", image], text=True)
    require("No problems found" in report, report)
    with image.open("rb") as f, tempfile.TemporaryDirectory() as temp:
        check_bmap(image, f)
        boot_part, root_part, loaders = boot_layout(f, machine)
        substrate = Path(temp) / "firmware"
        subprocess.run(["dpkg-deb", "-x", loader, substrate], check=True)
        check_loader(f, substrate / "usr/lib/u-boot" / machine, loaders)
        boot, root = Path(temp) / "boot", Path(temp) / "root"
        bootid = extract(f, boot_part, boot)
        rootid = extract(f, root_part, root)
        fstab = inspect(root, "cat /etc/fstab").decode()
        for mount, fsid in [("/boot", bootid), ("/", rootid)]:
            entries = [line.split() for line in fstab.splitlines() if line and not line.startswith("#")]
            require([e[:3] for e in entries if len(e) > 2 and e[1] == mount] ==
                    [["UUID=" + fsid, mount, "ext4"]], fstab)
        menu = inspect(boot, "cat /extlinux/extlinux.conf").decode()
        require(metadata.get("root_partuuid", root_part[3]) == root_part[3], "root PARTUUID metadata mismatch")
        rel, paths = boot_paths(menu, root_part[3], machine)
        # The next package update must reproduce the factory selection on
        # mounted BOOT without retaining the staging /boot/dtb/ override.
        product = inspect(root, "cat /etc/u-boot-menu/conf.d/90-product.conf").decode().splitlines()
        params, = re.findall(r"^[ \t]+append root=\S+ (.+)$", menu, re.M)
        require(product == ["U_BOOT_ROOT=root=PARTUUID=" + root_part[3],
                            f'U_BOOT_PARAMETERS="{params}"'], "product boot parameters")
        board_conf = inspect(root, "cat /usr/share/u-boot-menu/conf.d/50-board.conf").decode().splitlines()
        fdt = paths["fdt"].removeprefix(f"/dtb/{rel}/")
        require("U_BOOT_FDT_DIR=/dtb/" in board_conf and f'U_BOOT_FDT="{fdt}"' in board_conf,
                "runtime device tree selection")
        for stage in ("postinst", "postrm"):
            require(inspect(root, f"cat /etc/kernel/{stage}.d/zz-u-boot-menu"), "missing " + stage)
        for path in paths.values():
            require(b"Type: regular" in inspect(boot, "stat " + path), path)
        config_text = inspect(boot, "cat /config-" + rel).decode()
        profile = check_kernel(rel, config_text, metadata.get("kernel"), (YR_CORE if yr else CM5)["soc_family"])
        modules = (inspect(root, "cat /lib/modules/" + rel + "/modules.dep") or
                   inspect(root, "cat /usr/lib/modules/" + rel + "/modules.dep"))
        require(modules, "module index")
        dtb = inspect(boot, "cat " + paths["fdt"])
        require(dtb[:4].hex() == "d00dfeed" and
                dtb == (exports / Path(paths["fdt"]).name).read_bytes(), "DTB export mismatch")
        export_path = "/usr/lib/linux-image-" + paths["fdt"].removeprefix("/dtb/")
        require(dtb == inspect(root, "cat " + export_path), "DTB package copies differ")
        for key, suffix in [("linux", "-vmlinuz"), ("initrd", "-initrd.img")]:
            require(inspect(boot, "cat " + paths[key]) == (exports / (image.stem + suffix)).read_bytes(), key)
        archive = exports / (image.stem + "-initrd.img")
        init = subprocess.check_output(["lsinitramfs", archive], text=True,
                                       env={**os.environ, "TMPDIR": temp}).splitlines()
        require("init" in init and "usr/lib/modules/" + rel + "/modules.dep" in init, "initramfs")
        if yr:
            check_yr7635_initrd(config_text, init)
        require(not inspect(root, "cat /boot/extlinux/extlinux.conf"), "duplicate menu on rootfs")
        mux, = [key for key, tree in BOARD_TREES[machine].items() if fdt == f"rockchip/{tree}.dtb"]
        check_board_metadata(metadata, machine, mux, profile)
        board_id = f"{machine}-{mux}" if mux in ("i2c5", "uart1") else machine
        series = ".".join(rel.split(".")[:2])
        kernel_meta = f"linux-rf-{board_id}-{series}-{profile}"
        installed = check_inventory(inventory / image.name, inspect(root, "cat /var/lib/dpkg/status").decode(),
                                    kernel_meta)
        check_product(root, installed, metadata, args.desktop, profile)
        check_gpu(root, installed, metadata, machine, config_text, modules)
        check_camio_full(installed, machine)
        if "rk-camio-full" in installed:
            check_media_access(root)
        check_cpu_policy(root, installed, config_text, menu, machine)
        check_module_configs(root, installed, metadata.get("module_configs", {}), args.require_config)
        check_station(root, installed, info or {})
        if info and "wifi_powersave" in info:
            check_wifi_powersave(root, info["wifi_powersave"])
        if args.robot or (info and info.get("time_sync")):
            require("systemd-timesyncd" in installed and b"Type: symlink" in inspect(
                root, "stat /etc/systemd/system/sysinit.target.wants/systemd-timesyncd.service"),
                "automatic time synchronization disabled")
            require(b"PollIntervalMaxSec=256" in inspect(
                root, "cat /etc/systemd/timesyncd.conf.d/60-roboforge.conf").splitlines(),
                "missing timesyncd polling policy")
        if info and info["account"]:
            check_home(root, info["account"], info["models"], info.get("calibration"))
        if yr:
            check_yr7635_packages(root, installed, metadata, config_text)
            if args.vision or args.inference:
                require("gstreamer1.0-rockchip1" in installed, "missing Rockchip media bridge")
        else:
            check_models(root, installed, CM5["model_platform"])
        print("Filesystem UUIDs (BOOT, ROOTFS):", bootid, rootid)
        print("ROOTFS PARTUUID:", root_part[3])
        for pkg in ("u-boot-menu", "initramfs-tools", "linux-image-" + rel,
                    f"linux-dtb-{board_id}-{rel}",
                    kernel_meta, *args.require):
            require(pkg in installed, "missing " + pkg)
        require(not any(p.startswith("roboforge-boot") for p in installed), "obsolete boot manager")
        host_public = args.host_public_key
        if info and "ssh_host_mode" in info:
            bundled = image.parent / "host.pub"
            if info["ssh_host_mode"] == "firstboot":
                require(not host_public and not bundled.exists() and not (image.parent / "known_hosts").exists(),
                        "unexpected first boot host registration")
            elif host_public:
                require(host_public.suffix == ".pub" and not host_public.is_symlink()
                        and host_public.read_bytes().split()[:2] == bundled.read_bytes().split()[:2],
                        "unexpected delivery host key")
            if info["ssh_host_mode"] != "firstboot":
                host_public = bundled
            check_login(root, info["account"], image.parent / "login.pub")
        check_session(root, menu, installed,
                      args.desktop, args.autologin, host_public)
        if args.access:
            check_access(root, installed, args.access[0], Path(args.access[1]))
        board = exports / Path(paths["fdt"]).name
        if yr:
            driver = metadata.get("gpu_driver", metadata.get("gpu_stack"))
            # Pre-r12 software desktops shipped without a display route.
            dtb_version = installed[f"linux-dtb-{board_id}-{rel}"]
            hdmi = desktop != "none" and (driver == "panfrost" or subprocess.run(
                ["dpkg", "--compare-versions", dtb_version, "ge", "6.12.69+rfr12"]).returncode == 0)
            if hdmi:
                check_yr7635_hdmi_kernel(config_text)
            check_yr7635_devices(board, installed, driver, hdmi=hdmi)
        else:
            check_cm5_devices(board, mux, installed, desktop, config_text)
        if args.mdns:
            label = args.mdns.encode()
            require(inspect(root, "cat /etc/hostname").strip() == label, "system hostname")
            require(b"127.0.1.1 " + label in inspect(root, "cat /etc/hosts").splitlines(), "local hostname")
            require({"avahi-daemon", "libnss-mdns"} <= installed.keys(), "mDNS packages")
            conf = inspect(root, "cat /etc/avahi/avahi-daemon.conf")
            require(conf and not re.search(rb"^\s*(host-name|domain-name)\s*=", conf, re.M), "mDNS override")
            unit = "/etc/systemd/system/multi-user.target.wants/avahi-daemon.service"
            require(b"Type: symlink" in inspect(root, "stat " + unit), "Avahi not enabled")
            require(b"mdns" in inspect(root, "cat /etc/nsswitch.conf"), "mDNS resolution")
        ssh_password = args.ssh_password or bool(info and info.get("ssh_password"))
        if "sshd-regen-keys" in installed or ssh_password:
            policy = inspect(root, "cat /etc/ssh/sshd_config.d/10-roboforge.conf").splitlines()
            auth = b"yes" if ssh_password else b"no"
            methods = b"publickey password" if ssh_password else b"publickey"
            require(b"PasswordAuthentication " + auth in policy and b"AuthenticationMethods " + methods in policy,
                    "SSH authentication methods")
        if args.robot or args.network or args.vision or args.inference:
            libs = extract_libraries(root, Path(temp), args.robot)
        if args.robot:
            robot_smoke(root, Path(temp), libs, installed, inspect(boot, "cat /config-" + rel).decode(),
                        menu, args.robot, info or {}, machine)
        if args.network or args.robot:
            require("network-manager" in installed, "missing NetworkManager")
            network_smoke(root, Path(temp), libs)
        if args.vision or args.inference:
            config = inspect(boot, "cat /config-" + rel)
            require(b"CONFIG_ROCKCHIP_MULTI_RGA=y" in config and
                    b"CONFIG_ROCKCHIP_MPP_SERVICE=y" in config, "missing media drivers")
            board = exports / Path(paths["fdt"]).name
            labels = [] if yr else ["mpp_srv", "rga3_core0", "rga3_core1", "rga2", "rkvdec0", "rkvenc0"]
            if args.inference:
                require(b"CONFIG_ROCKCHIP_RKNPU=y" in config, "missing RKNPU driver")
                if not yr:
                    labels.extend(["rknpu", "rknpu_mmu"])
            for label in labels:
                node = subprocess.check_output(["fdtget", board, "/__symbols__", label],
                                               text=True).strip()
                status = subprocess.check_output(["fdtget", board, node, "status"], text=True)
                require(status.strip() == "okay", "disabled DT node: " + label)
            vision_smoke(Path(temp), libs)
            if args.inference:
                inference_smoke(root, Path(temp), installed, libs, board)
        print(menu, fstab, f"Installed: {len(installed)}")
        sha = digest(f, 0, image.stat().st_size)
        if info:
            require(sha == info["sha256"], "delivery image hash")
        print(sha, image)


if __name__ == "__main__":
    main()
