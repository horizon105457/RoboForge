# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the independently built ARM64 camera debs without a board or Wic."""
from email.parser import Parser
from graphlib import TopologicalSorter
import hashlib
import json
import os
import shutil
import re
from pathlib import Path
import subprocess
import tempfile
import unittest


@unittest.skipUnless(os.environ.get("RF_CAMERA_DEBS"), "set RF_CAMERA_DEBS to a trusted Isar deb directory")
class CameraPackages(unittest.TestCase):
    @staticmethod
    def source(deploy, recipe):
        directory = deploy.parents[1] / "isar-source/ubuntu-noble" / recipe
        dsc, = directory.glob("*.dsc")
        return dsc

    def check_stereo_message(self, root):
        prefix = root / "opt/ros/jazzy"
        share = prefix / "share"
        index = share / "ament_index/resource_index/rosidl_interfaces"
        self.assertEqual([path.name for path in index.iterdir()], ["scam_interfaces"])
        self.assertEqual(set((index / "scam_interfaces").read_text().splitlines()),
                         {"msg/StereoNv12.idl", "msg/StereoNv12.msg"})
        spec = share / "scam_interfaces/msg/StereoNv12.json"
        description = json.loads(spec.read_text())["type_description_msg"]["type_description"]
        self.assertEqual(description["type_name"], "scam_interfaces/msg/StereoNv12")
        # Jazzy FieldType codes for UINT64 and UINT8_ARRAY.
        fields = [(field["name"], field["type"]["type_id"], field["type"]["capacity"])
                  for field in description["fields"]]
        self.assertEqual(fields, [("sequence", 9, 0), ("exposure_start_us", 9, 0),
                                  ("pixels", 51, 3840 * 1200 * 3 // 2)])
        self.assertTrue((prefix / "include/scam_interfaces/scam_interfaces/msg/stereo_nv12.hpp").is_file())
        self.assertTrue(list((prefix / "lib").glob(
            "python*/site-packages/scam_interfaces/msg/_stereo_nv12.py")))
        for language in ("c", "cpp"):
            self.assertTrue((prefix / f"lib/libscam_interfaces__rosidl_typesupport_{language}.so").is_file())

    def full_provider(self, deploy):
        meta, = deploy.glob("rk-camio-csi-*/rk-camio-full_*_arm64.deb")
        self.assertIn(meta.parent.name, ("rk-camio-csi-isp30", "rk-camio-csi-isp39"))
        return meta

    def test_camera_payloads(self):
        """Inspect the exact deliverables, including maintainer scripts and ELF imports."""
        native = Path(os.environ["RF_CAMERA_DEBS"]).resolve()
        csi = self.full_provider(native).parent.name
        recipes = dict.fromkeys(("rk-camio", csi, "gstreamer1.0-rkrobot-unixfd"), native)
        if "RF_CAMERA_ROS_DEBS" in os.environ:
            recipes["rkrobot-usb-camera-ros"] = Path(os.environ["RF_CAMERA_ROS_DEBS"]).resolve()
        retired = re.compile(rb"org\.rkrobot\.Camera1|rkrobot_camera1_|rkrobot_camera_receiver_|"
                             rb"librkrobot-camera-api\.so\.2|startup_configuration|control\.sock|"
                             rb"RkrobotCameraFrameMetaV1|dpkg-divert|/etc/rkrobot|calibration_instance")
        owners = {}
        for recipe, base in recipes.items():
            dsc = Parser().parsestr(self.source(base, recipe).read_text(), headersonly=True)
            debs = list((base / recipe).glob("*.deb"))
            self.assertEqual({f.name.split("_", 1)[0] for f in debs},
                             set(re.split(r",\s*", dsc["Binary"])))
            for deb in debs:
                pkg = deb.name.split("_", 1)[0]
                with self.subTest(package=pkg), tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    subprocess.run(["dpkg-deb", "-R", deb, root], check=True)
                    fields = Parser().parsestr((root / "DEBIAN/control").read_text(), headersonly=True)
                    self.assertEqual(fields["Architecture"], "arm64")
                    self.assertEqual(fields["Version"], dsc["Version"])
                    self.assertEqual(fields["Package"], pkg)
                    if pkg == "rkrobot-usb-camera-interfaces":
                        self.check_stereo_message(root)
                    for path in root.rglob("*"):
                        if path.is_dir():
                            continue
                        name = path.relative_to(root).as_posix()
                        if recipe == "rkrobot-usb-camera-ros":
                            self.assertNotRegex(name, r"usb_dds_shm_trial|UsbStereoNv12|usb_stereo_nv12")
                        if not name.startswith("DEBIAN/"):
                            self.assertNotIn(name, owners)
                            owners[name] = pkg
                        self.assertNotRegex(name, r"(^etc/|/tests?/|/test-|\.so\.2$|/rig\.yaml$|"
                                                   r"camera1\.h|Camera1\.xml|receiver-policy|stereo-sei)")
                        if path.is_symlink() or name.startswith("usr/share/doc/"):
                            continue
                        data = path.read_bytes()
                        self.assertNotRegex(data, retired, name)
                        if recipe == "rkrobot-usb-camera-ros":
                            self.assertNotRegex(data, rb"usb_dds_shm_trial|UsbStereoNv12|usb_stereo_nv12|"
                                                      rb"/camera_vio/|submit_mono_ns|/proc/self/maps", name)
                        if data.startswith(b"\x7fELF"):
                            self.assertEqual(data[4:6], b"\x02\x01", name)
                            self.assertEqual(int.from_bytes(data[18:20], "little"), 183, name)
        lib = "usr/lib/aarch64-linux-gnu/"
        gst = lib + "gstreamer-1.0/"
        self.assertNotIn(gst + "libgstunixfd.so", owners)
        self.assertEqual(owners[gst + "libgstrkrobotunixfd.so"], "gstreamer1.0-rkrobot-unixfd")
        self.assertEqual(owners[lib + "camio/platform.so"], csi)
        self.assertEqual(owners[lib + "librkrobot-camera-api.so.3"], "librkrobot-camera-api3")
        self.assertEqual(owners["usr/share/doc/rkrobot-camera-api/examples/receive.cpp"], "rkrobot-camera-dev")
        for suffix in ("socket", "service"):
            self.assertEqual(owners["usr/lib/systemd/system/rk-camio@." + suffix], "rk-camio")
        if "rkrobot-usb-camera-ros" in recipes:
            self.assertEqual(owners["usr/libexec/rkrobot/usb-camera-ros"], "rkrobot-usb-camera-ros")
            self.assertEqual(owners["opt/ros/jazzy/share/scam_interfaces/msg/StereoNv12.msg"],
                             "rkrobot-usb-camera-interfaces")

    def test_camio_dependencies(self):
        deploy = Path(os.environ["RF_CAMERA_DEBS"]).resolve()
        meta = self.full_provider(deploy)
        csi = meta.parent.name
        deps = subprocess.check_output(["dpkg-deb", "-f", meta, "Depends"], text=True)
        version = subprocess.check_output(["dpkg-deb", "-f", meta, "Version"], text=True).strip()
        self.assertIn(f"{csi} (= {version})", deps)
        self.assertEqual(deps.count("rk-camio-csi-"), 1)
        for part in ("rk-camio", "rk-camio-preview", "rk-camio-rga", "rkrobot-scam-source"):
            self.assertIn(part, [dep.split()[0] for dep in deps.split(",")])
        self.assertNotIn("rkrobot-camera-dev", deps)
        self.check_dependencies(deploy, (csi,))

    def test_generic_dependencies(self):
        deploy = Path(os.environ["RF_CAMERA_DEBS"]).resolve()
        self.check_dependencies(deploy, ("rk-camio", "rk-camio-preview", "rk-camio-rga", "rkrobot-camera-dev",
                                         "librkrobot-camera-api3",
                     "gstreamer1.0-rkrobot-unixfd", "rkrobot-scam-source"))

    def check_dependencies(self, deploy, packages):
        for name in packages:
            recipe = name if name.startswith(("gstreamer1.0-", "rk-camio-csi-")) else "rk-camio"
            folder = deploy / recipe
            deb, = folder.glob(name + "_*_arm64.deb")
            contents = subprocess.check_output(["dpkg-deb", "-c", deb], text=True)
            self.assertNotIn("/usr/libexec/rkrobot-tests/", contents)
            depends = subprocess.check_output(["dpkg-deb", "-f", deb, "Depends"], text=True)
            self.assertNotRegex(depends, r"(^|[ ,|])rkrobot-camera([ ,|]|$)")
            if name.startswith("rk-camio-csi-"):
                runtime = "rockchip-rkaiq-runtime"
                if name == "rk-camio-csi-isp39":
                    runtime = "rockchip-rkaiq-isp39-runtime"
                    conflicts = subprocess.check_output(["dpkg-deb", "-f", deb, "Conflicts"], text=True)
                    self.assertIn("rk-camio-csi-isp30", conflicts)
                self.assertIn(f"{runtime} (>= 6.33.0)", depends)
                self.assertIn(f"{runtime} (<< 6.33.1~)", depends)
                self.assertNotIn("rockchip-rkaiq", depends.replace(runtime, ""))
            else:
                self.assertNotRegex(depends, "rkaiq|rk-camio-csi|rk-camio-full")
                if name != "rk-camio-rga":
                    self.assertNotRegex(depends, "rockchip-rga-abi|rk-camio-rga")
            if name == "rk-camio":
                self.assertIn("gstreamer1.0-rkrobot-unixfd", depends)
                self.assertIn("librkrobot-camera-api3", depends)
                for extra in ("plugins-ugly", "rtspserver", "scam", "ros-", "preview"):
                    self.assertNotIn(extra, depends)
            if name == "rk-camio-rga":
                self.assertIn("rockchip-rga-abi (= 1.3.13)", depends)
                self.assertNotIn("rockchip-rga-runtime", depends)
                self.assertIn("COPYING.Apache-2.0.gz", contents)
                self.assertNotIn("rga-kernel-abi.h", contents)
            if name == "rk-camio-preview":
                self.assertRegex(depends, r"plugins-ugly\s*\|\s*gstreamer1.0-rockchip1")
                self.assertIn("rtspserver", depends)

    @unittest.skipUnless(os.environ.get("RF_CAMERA_ROS_DEBS"), "set both camera package directories")
    def test_camera_dependency_graphs(self):
        # Use the local Isar artifacts, including the actual shlibdeps output.
        # Count each named local alternative conservatively. APT resolves versions.
        def names(field):
            return set(re.findall(r"(?:^|[,|])\s*([a-z0-9][a-z0-9.+-]*)", field))

        native = Path(os.environ["RF_CAMERA_DEBS"]).resolve()
        ros = Path(os.environ["RF_CAMERA_ROS_DEBS"]).resolve()
        sources = dict.fromkeys(("rk-camio", "gstreamer1.0-rkrobot-unixfd", "rk-camio-csi-isp30",
                                 "rockchip-rkaiq-runtime", "rockchip-rkaiq-isp30-headers"), native)
        sources.update(dict.fromkeys(("gstreamer-rockchip", "rockchip-mpp", "rockchip-rga-dev",
                                      "rockchip-rga-runtime", "rkrobot-usb-camera-ros"), ros))
        owner, build, runtime = {}, {}, {}
        for recipe, deploy in sources.items():
            dsc = self.source(deploy, recipe)
            control = Parser().parsestr(dsc.read_text(), headersonly=True)
            self.assertEqual(control["Source"], recipe)
            build[recipe] = names(",".join(control.get(key, "") for key in (
                "Build-Depends", "Build-Depends-Arch", "Build-Depends-Indep")))
            for package in names(control["Binary"]):
                self.assertNotIn(package, owner)
                owner[package] = recipe
                deb, = (deploy / recipe).glob(f"{package}_*.deb")
                fields = subprocess.check_output(["dpkg-deb", "-f", deb], text=True)
                binary = Parser().parsestr(fields, headersonly=True)
                if recipe == "rkrobot-usb-camera-ros":
                    contents = subprocess.check_output(["dpkg-deb", "-c", deb], text=True)
                    self.assertNotIn("preview", contents)
                    self.assertNotIn("/test-input", contents)
                self.assertEqual(binary["Package"], package)
                self.assertEqual(binary["Version"], control["Version"])
                runtime[package] = names(binary.get("Pre-Depends", "") + "," + binary.get("Depends", ""))
                self.assertNotIn("rkrobot-camera", runtime[package])

        self.assertNotIn("rkrobot-usb-camera-preview", owner)
        self.assertEqual(owner["rkrobot-camera-dev"], "rk-camio")
        self.assertEqual(owner["rkrobot-scam-source"], "rk-camio")
        self.assertIn("rkrobot-camera-dev", build["rkrobot-usb-camera-ros"])
        self.assertIn("rkrobot-scam-source", runtime["rkrobot-usb-camera-ros"])
        # A build edge points to the source producing the requested binary.
        # Do not discard self-edges: a source cannot bootstrap from its own -dev.
        builds = {src: {owner[p] for p in deps if p in owner} for src, deps in build.items()}
        tuple(TopologicalSorter(builds).static_order())
        closure = {}
        for pkg in TopologicalSorter(runtime).static_order():
            direct = runtime.get(pkg, set())
            closure[pkg] = direct.union(*(closure[p] for p in direct))

        self.assertEqual(closure["rk-camio"] & owner.keys(),
                         {"librkrobot-camera-api3", "gstreamer1.0-rkrobot-unixfd"})
        self.assertEqual(closure["rk-camio-csi-isp30"] & owner.keys(),
                         {"librkrobot-camera-api3", "rockchip-rkaiq-runtime"})
        self.assertIn("librkrobot-camera-api3", closure["rkrobot-usb-camera-ros"])
        for root in ("rk-camio", "rkrobot-usb-camera-ros"):
            self.assertFalse({p for p in closure[root] if p.endswith("-preview")})
        self.assertFalse({p for p in closure["rk-camio"] if p.startswith(("ros-", "rkrobot-usb-camera-"))})
        self.assertNotIn("rk-camio", closure["rkrobot-usb-camera-ros"])
        self.assertNotIn("gstreamer1.0-rkrobot-unixfd", closure["rkrobot-usb-camera-ros"])
        self.assertFalse(closure["rkrobot-usb-camera-interfaces"] & owner.keys())
        self.assertFalse(closure["librkrobot-camera-api3"] & owner.keys())

    def build_fixtures(self, root, deploy):
        # Rebuild just the tests from the same Isar sources as the installed debs.
        # Use the deployed ABI and the target's pkg-config files, never host plugins.
        lib = root / "usr/lib/aarch64-linux-gnu"
        # Link the target libc directly without the host cross sysroot's linker script.
        (lib / "libc.so").write_text("GROUP ( libc.so.6 AS_NEEDED ( ld-linux-aarch64.so.1 ) )\n")
        env = dict(os.environ, RGA_PREFIX=str(root / "usr"), CC="aarch64-linux-gnu-gcc", CXX="aarch64-linux-gnu-g++",
                   LDFLAGS=f"-L{lib} -Wl,-rpath-link,{lib}", PKG_CONFIG_PATH="",
                   PKG_CONFIG_SYSROOT_DIR=str(root), PKG_CONFIG_ALLOW_SYSTEM_CFLAGS="1",
                   PKG_CONFIG_LIBDIR=f"{lib}/pkgconfig:{root}/usr/share/pkgconfig")
        def unpack(repo, recipe, name):
            folder = root / name
            subprocess.run(["dpkg-source", "-x", self.source(repo, recipe), folder], check=True)
            return folder

        (lib / "libstdc++.so").symlink_to("libstdc++.so.6")
        candidate = os.environ.get("RF_CAMIO_WORKTREE")
        if candidate:
            checkout = Path(candidate).resolve()
            native = root / "native"
            for part in ("api", "scam"):
                shutil.copytree(checkout / part, native / part, ignore=shutil.ignore_patterns(
                    "generated", "*.o", "*.so", "*.bin"))
                subprocess.run(["make", "-j3", "install", f"DESTDIR={root}"],
                               cwd=native / part, env=env, check=True)
        else:
            native = unpack(deploy, "rk-camio", "native")
            checkout = native
        self.assertTrue((lib / "librkrobot-camera-api.so.3").is_file())
        self.assertFalse((lib / "librkrobot-camera-api.so.2").exists())
        self.assertEqual({f.name for f in (root / "usr/include/rkrobot").iterdir()},
                         {"source-interface.h", "sensor-frame.h", "video-layout.h", "frame-meta.h"})
        subprocess.run(["make", "-B", "-o", "all", "test-receive-example"],
                       cwd=native / "api", env=env, check=True)
        for part in ("api", "scam"):
            subprocess.run(["make", "-B", "-j2", "-o", "all", "tests"], cwd=native / part,
                           env=env, check=True)
        tests = ["native/api/test-sensor-frame", "native/scam/test-parser",
                 "native/scam/test-view", "native/scam/test-plugin"]
        if os.environ.get("RF_CAMERA_ROS_DEBS"):
            deploy_ros = Path(os.environ["RF_CAMERA_ROS_DEBS"]).resolve()
            if candidate:
                ros = root / "ros"
                for part in ("src", "tests", "include", "msg"):
                    shutil.copytree(checkout.parent / "scam-ros2" / part, ros / part)
                self.compile_ros_candidate(root, ros, env, deploy_ros)
            else:
                ros = unpack(deploy_ros, "rkrobot-usb-camera-ros", "ros")
            subprocess.run([env["CXX"], "-std=c++17", "-I" + str(root / "usr/include"),
                            "tests/test_rig.cpp", "-o", "test-rig", *env["LDFLAGS"].split(),
                            "-lyaml-cpp"], cwd=ros, env=env, check=True)
            tests.append("ros/test-rig")
            flags = subprocess.check_output(["pkg-config", "--cflags", "--libs",
                                             "rkrobot-camera-api"], env=env, text=True)
            subprocess.run([env["CXX"], "-std=c++17", "-Iinclude", "tests/test_input.cpp",
                            "src/input.cpp", "-o", "test-input", *env["LDFLAGS"].split(),
                            *flags.split()], cwd=ros, env=env, check=True)
            tests.append("ros/test-input")
        if candidate:
            self.build_camio_candidate(root, env, checkout)
        self.build_camio_tests(root, env, checkout, candidate)
        for name, source, targets in [
            ("rga", "rga", ["test-layout", "test-plugin"]),
            ("csi", "rockchip/camera-csi", ["test-devices", "test-controls",
             "test-platform", "test-source", "libfixture-camera-platform.so",
             "libfixture-camera-platform-bad.so"]),
        ]:
            shutil.copytree(checkout / source, root / name, ignore=shutil.ignore_patterns(
                "*.so", "*.o", "*.bin"))
            if candidate:
                targets.append("all")
            subprocess.run(["make", "-B", "-j3", *targets], cwd=root / name, env=env, check=True)
        tests.extend(["rga/test-layout", "rga/test-plugin", "csi/test-controls",
                      "csi/test-devices", "csi/test-platform", "csi/test-source"])
        if candidate:
            stage = root / "staged"
            for name in ("stream", "rga"):
                subprocess.run(["make", "install", f"DESTDIR={stage}"], cwd=root / name,
                               env=env, check=True)
            for name in ("rk-camio", "rk-camio-preview", "rk-camio-rga"):
                for path in (checkout / f"debian/{name}.install").read_text().splitlines():
                    self.assertTrue(list(stage.glob(path)), path)
            if vendor := os.environ.get("RF_CAMIO_ISP30_DEB"):
                archive = Path(vendor).resolve()
                self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(),
                                 "1e104d4eb086997870d5f8db275b673660888ff0ab08b027ecf2d5e46d08b7e1")
                subprocess.run(["dpkg-deb", "-x", archive, root / "vendor"], check=True)
                shutil.copytree(checkout / "rockchip/camera-rkaiq", root / "isp30",
                                ignore=shutil.ignore_patterns("*.so", "*.o"))
                subprocess.run(["make", "-B", "-j3", "install", "ISP_ABI=30", f"DESTDIR={stage}",
                                "CSI_DIR=../csi", "AIQ_INCLUDE_DIR=../vendor/usr/include/rkaiq"],
                               cwd=root / "isp30", env=env, check=True)
                self.assertTrue((stage / "usr/lib/aarch64-linux-gnu/camio/platform.so").is_file())
                self.assertTrue((stage / "usr/lib/aarch64-linux-gnu/gstreamer-1.0/libgstrkrobotcsi.so").is_file())
        return tests

    def compile_ros_candidate(self, root, ros, env, deploy):
        # Reuse generated headers only when the source message matches the deployed interface.
        folder = deploy / "rkrobot-usb-camera-ros"
        interfaces, = folder.glob("rkrobot-usb-camera-interfaces_*_arm64.deb")
        subprocess.run(["dpkg-deb", "-x", interfaces, root], check=True)
        prefix = root / "opt/ros/jazzy"
        message = "msg/StereoNv12.msg"
        self.assertEqual((prefix / "share/scam_interfaces" / message).read_bytes(),
                         (ros / message).read_bytes())
        cache = Path(os.environ.get("RF_ARM64_DEPS", "cache/downloads/deb/ubuntu-noble"))
        # Keep the Jazzy include tree separate from the GStreamer test sysroot.
        ros_headers = root / "ros-headers"
        for archive in sorted(cache.glob("ros-jazzy-*_arm64.deb")):
            subprocess.run(["dpkg-deb", "-x", archive, ros_headers], check=True)
        include = ros_headers / "opt/ros/jazzy/include"
        headers = ["-I" + str(f) for f in sorted(include.iterdir()) if f.is_dir()]
        headers.append("-I" + str(prefix / "include/scam_interfaces"))
        flags = subprocess.check_output(["pkg-config", "--cflags", "rkrobot-camera-api",
                                         "gstreamer-app-1.0"], env=env, text=True)
        cxx = [env["CXX"], "-std=c++17", "-Iinclude", *flags.split()]
        subprocess.run([*cxx, *headers, "-c", "src/driver.cpp", "-o", "driver.o"],
                       cwd=ros, env=env, check=True)

    def build_camio_candidate(self, root, env, checkout):
        # Candidate sources are only used in this temporary test tree.
        plugin = root / "extension"
        shutil.copytree(checkout / "unixfd", plugin, ignore=shutil.ignore_patterns("*.so"))
        archive = Path("cache/downloads/gst-plugins-bad1.0_1.24.2.orig.tar.xz")
        self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(),
                         "448e32787bc82b586c6cb2f81c9a8ef404fea4f77f25566fe06e597a3f59136b")
        subprocess.run(["sh", "prepare.sh", archive.resolve()], cwd=plugin, check=True)
        subprocess.run(["make", f"GST_BAD_SOURCE={plugin}"], cwd=plugin, env=env, check=True)
        self.check_plugin_install(root, plugin, env)

    def build_camio_tests(self, root, env, checkout, candidate):
        shutil.copytree(checkout / "stream", root / "stream", ignore=shutil.ignore_patterns(
            "rk-camio", "preview", "*.o", "test-source", "holder", "slow-reader"))
        targets = ["all", "fixtures"] if candidate else ["test-startup", "test-config"]
        subprocess.run(["make", "-j2", *targets], cwd=root / "stream",
                       env=env, check=True)
        flags = subprocess.check_output(["pkg-config", "--cflags", "--libs",
                                         "gstreamer-app-1.0", "gstreamer-allocators-1.0"],
                                        env=env, text=True)
        subprocess.run([env["CC"], "-Wall", "-Werror", checkout / "unixfd/tests/test-isolation.c",
                        "-o", root / "test-isolation", *env["LDFLAGS"].split(), *flags.split()],
                       env=env, check=True)

    def check_plugin_install(self, root, plugin, env):
        package = "gstreamer1.0-rkrobot-unixfd"
        subprocess.run(["make", "-f", "debian/rules", "DEB_HOST_MULTIARCH=aarch64-linux-gnu",
                        "override_dh_auto_install"], cwd=plugin, env=env, check=True)
        folder = "usr/lib/aarch64-linux-gnu/gstreamer-1.0"
        staged = plugin / "debian" / package / folder
        self.assertEqual([p.name for p in staged.iterdir()], ["libgstrkrobotunixfd.so"])
        self.assertFalse(list((plugin / "debian").glob("*.postinst")))
        self.assertTrue((root / folder / "libgstunixfd.so").is_file())

    def test_arm64_camera_fixtures(self):
        deploy = Path(os.environ["RF_CAMERA_DEBS"]).resolve()
        cache = Path(os.environ.get("RF_ARM64_DEPS", "cache/downloads/deb/ubuntu-noble"))
        libs = """libc6 libgcc-s1 libstdc++6 libglib2.0-0t64 libffi8 libpcre2-8-0
            libgstreamer1.0-0 libgstreamer-plugins-base1.0-0 gstreamer1.0-plugins-base
            liborc-0.4-0t64 libdrm2 libunwind8 libdw1t64 libelf1t64 zlib1g liblzma5
            libbz2-1.0 libcap2 libzstd1 libmount1 libblkid1 libselinux1
            libglib2.0-dev libgstreamer1.0-dev libgstreamer-plugins-base1.0-dev
            libffi-dev libpcre2-dev libmount-dev libblkid-dev liborc-0.4-dev
            libunwind-dev libdw-dev libelf-dev zlib1g-dev libselinux1-dev
            libsepol-dev libzstd-dev liblzma-dev libdrm-dev""".split()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def extract(folder, name):
                files = list(folder.glob(name + "_*_arm64.deb"))
                self.assertEqual(len(files), 1, (folder, name, files))
                subprocess.run(["dpkg-deb", "-x", files[0], root], check=True)
            for name in libs:
                extract(cache, name)
            header, = (deploy / "rockchip-rga-ioctl-dev").glob("rockchip-rga-ioctl-dev_*_all.deb")
            subprocess.run(["dpkg-deb", "-x", header, root], check=True)
            if not os.environ.get("RF_CAMIO_WORKTREE"):
                for name in ("librkrobot-camera-api3", "rkrobot-camera-dev", "rkrobot-scam-source",
                             "rk-camio", "rk-camio-rga", "rk-camio-preview"):
                    extract(deploy / "rk-camio", name)
                csi = self.full_provider(deploy).parent.name
                if csi == "rk-camio-csi-isp39":
                    runtime = "rockchip-rkaiq-isp39-runtime"
                    aiq = root / "usr/lib/rkrobot/aiq/isp39/librkaiq.so"
                else:
                    runtime = "rockchip-rkaiq-runtime"
                    aiq = root / "usr/lib/aarch64-linux-gnu/librkaiq.so"
                for recipe in ("gstreamer1.0-rkrobot-unixfd", csi, runtime):
                    extract(deploy / recipe, recipe)
                tags = subprocess.check_output(["readelf", "-d", aiq], text=True)
                self.assertNotRegex(tags, r"\((?:RPATH|RUNPATH)\)")
            extract(cache, "gstreamer1.0-plugins-bad")
            for name in ("gstreamer1.0-plugins-good", "libgstreamer-plugins-bad1.0-0",
                         "libgudev-1.0-0", "libudev1", "libv4l-0t64", "libv4lconvert0t64",
                         "libjpeg-turbo8", "libx11-6", "libxcb1", "libxau6", "libxdmcp6",
                         "libbsd0", "libmd0"):
                extract(cache, name)
            media = Path(os.environ.get("RF_CAMERA_ROS_DEBS", deploy)).resolve()
            for recipe, name in (("gstreamer-rockchip", "gstreamer1.0-rockchip1"),
                                 ("rockchip-mpp", "librockchip-mpp1"),
                                 ("rockchip-rga-runtime", "rockchip-rga-runtime")):
                extract(media / recipe, name)
            extract(cache, "libyaml-cpp-dev")
            extract(cache, "libyaml-cpp0.8")
            extract(cache, "libgstrtspserver-1.0-dev")
            extract(cache, "libgstrtspserver-1.0-0")
            tests = self.build_fixtures(root, deploy)
            # The fixture execs argv[0] for its second process. Route both
            # through the guest loader without requiring host binfmt changes.
            wrapper = root / "run"
            wrapper.write_text("""#!/bin/sh
exec qemu-aarch64-static ./usr/lib/aarch64-linux-gnu/ld-linux-aarch64.so.1 \\
  --inhibit-cache --library-path ./usr/lib/aarch64-linux-gnu --argv0 "$0" \\
  ./native/api/test-unixfd-frame "$@"
""")
            wrapper.chmod(0o700)
            gst = root / "usr/lib/aarch64-linux-gnu/gstreamer-1.0"
            plugins = root / "plugins"
            plugins.mkdir()
            for so in ("libgstunixfd.so", "libgstapp.so", "libgstcoreelements.so",
                       "libgstvideo4linux2.so", "libgstrtp.so", "libgstvideoparsersbad.so",
                       "libgstrockchipmpp.so", "libgstrkrobotscam.so"):
                self.assertTrue((gst / so).exists(), so)
                (plugins / so).symlink_to(gst / so)
            for relative in ("extension/libgstrkrobotunixfd.so", "rga/libgstrkrobotrga.so",
                             "csi/libgstrkrobotcsi.so"):
                name = Path(relative).name
                source = root / relative if os.environ.get("RF_CAMIO_WORKTREE") else gst / name
                self.assertTrue(source.is_file(), source)
                (plugins / name).symlink_to(source)
            tests.extend(["stream/test-config", "stream/test-startup"])
            env = {"HOME": tmp, "TMPDIR": tmp, "PATH": os.environ["PATH"], "LC_ALL": "C",
                   "GST_REGISTRY_FORK": "no", "GST_PLUGIN_SYSTEM_PATH_1_0": str(plugins),
                   "GST_REGISTRY_1_0": str(root / "registry.bin")}
            loader = ["qemu-aarch64-static", "./usr/lib/aarch64-linux-gnu/ld-linux-aarch64.so.1",
                      "--inhibit-cache", "--library-path", "./usr/lib/aarch64-linux-gnu"]
            for test in tests:
                with self.subTest(test=test):
                    args = [root / test]
                    if test == "ros/test-rig":
                        args.append(root / "ros/tests/rig.yaml")
                    if test == "stream/test-config" and (root / "ros/tests/rig.yaml").exists():
                        rig = root / "ros/tests/rig.yaml"
                        config = root / "calibrated.yaml"
                        config.write_text(f"""config_version: 3
vio: &fixture
  enabled: true
  calibration: {rig}
  source:
    factory: rkrobotscamsrc
    properties: device=/dev/v4l/by-id/fixture width=4000 height=1200 fps-n=30 fps-d=1
wrong: *fixture
""")
                        args.append(config)
                    if test == "rga/test-plugin":
                        args.append(plugins / "libgstrkrobotrga.so")
                    if test == "csi/test-source":
                        args.append(plugins / "libgstrkrobotcsi.so")
                    if test == "native/scam/test-plugin":
                        args.append(gst / "libgstrkrobotscam.so")
                    subprocess.run(loader + args, cwd=root, env=env, timeout=30, check=True)
            subprocess.run([wrapper], cwd=root, env=env, timeout=40, check=True)
            example = root / "receive"
            example.write_text(wrapper.read_text().replace("test-unixfd-frame", "test-receive-example"))
            example.chmod(0o700)
            args = [wrapper, "--example", example]
            if (root / "ros/tests/rig.yaml").is_file():
                args.append(root / "ros/tests/rig.yaml")
            subprocess.run(args, cwd=root, env=env, timeout=20, check=True)
            subprocess.run([wrapper, "--upstream"], cwd=root, env=env, timeout=40, check=True)
            for mode in ("upstream", "bounded", "oversized"):
                subprocess.run(loader + ["./test-isolation", mode], cwd=root, env=env,
                               timeout=25, check=True)
            checks = [([], 2), (["/dev/null", "test.sock", "0", "600", "30"], 2),
                      (["/dev/null", "test.sock", "scam"], 1)]
            binary = "./usr/bin/rk-camio"
            if os.environ.get("RF_CAMIO_WORKTREE"):
                binary = "./stream/rk-camio"
            checks.extend([(["--config", "stream/tests/pipelines.yaml", "--instance", "raw"], 1),
                           (["--config", "stream/tests/pipelines.yaml", "--instance", "disabled"], 2),
                           (["--config", "stream/tests/pipelines.yaml"], 2),
                           (["--max-inflight=1", "/dev/null", "x", "scam"], 2),
                           (["--max-inflight=2", "/dev/null", "x", "scam"], 1)])
            for args, status in checks:
                run = subprocess.run(loader + [binary] + args, cwd=root,
                                     env=env, timeout=10, stderr=subprocess.PIPE)
                self.assertEqual(run.returncode, status, run.stderr)
                self.assertFalse((root / "test.sock").exists())


@unittest.skipUnless(os.environ.get("RF_ISP39_DEBS"), "requires trusted RK3576 ISP39 packages")
class ISP39Packages(unittest.TestCase):
    def test_vendor_pair(self):
        deploy = Path(os.environ["RF_ISP39_DEBS"])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for suffix in ("headers", "runtime"):
                name = "rockchip-rkaiq-isp39-" + suffix
                deb, = (deploy / name).glob(name + "_6.33.0+*_arm64.deb")
                subprocess.run(["dpkg-deb", "-x", deb, root], check=True)
                source = (root / "usr/share/doc" / name / "SOURCE.roboforge").read_text()
                self.assertIn("camera_engine_rkaiq_rk3576_arm64.deb", source)
            include = root / "usr/include/rkrobot/camera/isp39"
            for header in ("common/rk-isp39-config.h", "uAPI2/rk_aiq_user_api2_sysctl.h"):
                self.assertTrue((include / header).is_file())
            library, = root.rglob("librkaiq.so")
            self.assertEqual(library, root / "usr/lib/rkrobot/aiq/isp39/librkaiq.so")
            elf = subprocess.check_output(["readelf", "-hd", library], text=True)
            self.assertIn("AArch64", elf)
            self.assertNotRegex(elf, r"\((?:RPATH|RUNPATH)\)")
            self.assertFalse(list(root.rglob("*.service")))
            self.assertFalse(list(root.rglob("*.json")))
