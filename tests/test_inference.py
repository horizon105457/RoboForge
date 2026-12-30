# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline ARM64 ABI and model contract checks. No target or model required."""
import hashlib
import http.client
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import time
import unittest

from scripts.product import ROOT
from product_fixture import resolve


class InferenceRecipes(unittest.TestCase):
    def test_yolo_source(self):
        header = resolve(ROOT / "config/products/full.yml")[1]["local_conf_header"]["zz_rf_product"]
        self.assertIn("RF_GIT_REV_rkrobot-yolo", header)
        self.assertNotIn("RF_RELEASE_REPO:pn-rkrobot-yolo", header)
        deps = next(line for line in header.splitlines() if line.startswith("DEPENDS:append:pn-rkrobot-yolo "))
        for dep in ("rkrobot-camera-dev", "rockchip-rknn-dev", "rockchip-rga-dev"):
            self.assertIn(dep, deps)

    def test_opt_in_layers_and_model_inputs(self):
        base = ROOT / "tests/fixtures/recipes"
        robot, platform, apps = [
            resolve(base / name)[1]["local_conf_header"]["zz_rf_product"]
            for name in ("cm5-robot.yml", "cm5-inference.yml", "cm5-robot-ai.yml")]
        layers = resolve(base / "cm5-robot-ai.yml")[1]["repos"]["roboforge"]["layers"]
        for name in ("modules", "camera", "inference"):
            self.assertIn("layers/meta-roboforge-" + name, layers)
        self.assertNotIn("npu.inc", robot)
        self.assertIn('RF_FEATURES = "realtime multimedia npu gstreamer opencv ros2 docker"', platform)
        for key in ("RKNN", "RKLLM"):
            self.assertIn(f'RF_FEATURE_NPU_{key} = "1"', platform)
        self.assertNotIn("rkrobot-yolo", platform)
        self.assertIn("rkrobot-yolo", apps)
        self.assertIn("rkrobot-llm", apps)
        self.assertIn("rk-camio-full", apps)
        self.assertNotIn("rk-camio-full", platform)
        self.assertNotIn("camera-iq-ov13855", apps)
        self.assertNotIn("rkrobot-usb-camera-ros", apps)
        self.assertNotIn("RF_INPUT_BUNDLE", apps)
        with tempfile.TemporaryDirectory() as tmp:
            product = Path(tmp) / "models.yml"
            product.write_text(f"extends: ['{base}/cm5-robot-ai.yml']\nmodules:\n"
                               "  rkrobot-yolo: {inputs: {config: local/test.yaml}}\n"
                               "native:\n  rkrobot-yolo-model: {inputs: {bundle: local/models/test}}\n")
            lines = resolve(product)[1]["local_conf_header"]["zz_rf_product"]
            self.assertIn('RF_INPUT_CONFIG:pn-rkrobot-yolo = "/work/local/test.yaml"', lines)
            self.assertIn('RF_INPUT_BUNDLE:pn-rkrobot-yolo-model = "/work/local/models/test"', lines)
            self.assertNotIn("rkrobot-llm-model", lines)


@unittest.skipUnless(os.environ.get("RF_NPU_DEBS"), "requires trusted NPU debs")
class VendorPackages(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("RF_ARM64_DEPS"), "requires trusted Noble ARM64 dependencies")
    def test_arm64_runtime_imports(self):
        deploy = Path(os.environ["RF_NPU_DEBS"])
        cache = Path(os.environ["RF_ARM64_DEPS"])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def extract(directory, name):
                deb, = [d for d in directory.glob(name + "_*.deb") if d.name.endswith(("_arm64.deb", "_all.deb"))]
                subprocess.run(["dpkg-deb", "-x", deb, root], check=True)

            for name in """libc6 libgcc-s1 libstdc++6 libgomp1 libffi8 libexpat1 libzstd1 libbz2-1.0
                    liblzma5 libcrypt1 libssl3t64 zlib1g libblas3 liblapack3 libgfortran5 libuuid1
                    libpython3.12-minimal libpython3.12-stdlib python3.12-minimal python3-numpy python3-psutil
                    python3-ruamel.yaml python3-ruamel.yaml.clib""".split():
                extract(cache, name)
            for name in ("rockchip-rknn-runtime", "rockchip-rknn-lite2", "rockchip-rkllm"):
                extract(deploy / name, name)
            libs = root / "usr/lib/aarch64-linux-gnu"
            env = dict(PATH=os.environ["PATH"], HOME=tmp, LC_ALL="C", PYTHONHOME=str(root / "usr"),
                       PYTHONPATH=str(root / "usr/lib/python3/dist-packages"))
            prefix = root / "interpreter"
            (prefix / "lib").mkdir(parents=True)
            (prefix / "lib/ld-linux-aarch64.so.1").symlink_to(libs / "ld-linux-aarch64.so.1")
            subprocess.run(["qemu-aarch64-static", "-L", prefix, "-E",
                            f"LD_LIBRARY_PATH={libs}:{libs}/blas:{libs}/lapack",
                            root / "usr/bin/python3.12", "-B", "-S", "-c", """
import ctypes
from rknnlite.api import RKNNLite
assert RKNNLite.NPU_CORE_0 == 1 and RKNNLite.NPU_CORE_1 == 2
assert ctypes.CDLL('librknnrt.so').rknn_init
assert ctypes.CDLL('librkllmrt.so').rkllm_init
"""], cwd=root, env=env, check=True, timeout=240)

    def test_upstream_payload_and_notice(self):
        deploy = Path(os.environ["RF_NPU_DEBS"])
        for package, payload, origin in (
            ("rockchip-rknn-runtime", "lib/aarch64-linux-gnu/librknnrt.so", "rknn"),
            ("rockchip-rknn-dev", "include/rknn_api.h", "rknn"),
            ("rockchip-rkllm", "lib/aarch64-linux-gnu/librkllmrt.so", "rkllm"),
            ("rockchip-rkllm-dev", "include/rkllm.h", "rkllm"),
        ):
            with self.subTest(package=package), tempfile.TemporaryDirectory() as tmp:
                deb, = (deploy / package).glob(f"{package}_*_arm64.deb")
                subprocess.run(["dpkg-deb", "-x", deb, tmp], check=True)
                doc = Path(tmp) / "usr/share/doc" / package
                asset, notice = (doc / "SOURCE.roboforge").read_text().splitlines()
                base = {"rknn": "https://github.com/airockchip/rknn-toolkit2/blob/",
                        "rkllm": "https://gitee.com/airockchip/rknn-llm/raw/"}[origin]
                digest, url = notice.split()
                self.assertEqual(hashlib.sha256((doc / "copyright").read_bytes()).hexdigest(), digest)
                self.assertTrue(url.startswith(base))
                self.assertRegex(url.removeprefix(base), r"^[0-9a-f]{40}/LICENSE$")
                digest, url_asset = asset.split()
                self.assertTrue(url_asset.startswith(url.removesuffix("LICENSE")))
                self.assertTrue(url_asset.endswith("/" + Path(payload).name))
                self.assertEqual(hashlib.sha256((Path(tmp) / "usr" / payload).read_bytes()).hexdigest(), digest)


@unittest.skipUnless(os.environ.get("RF_INFERENCE_DEBS"), "requires Noble ARM64 packages")
class InferenceTests(unittest.TestCase):
    def test_npu_access_package(self):
        deploy = Path(os.environ["RF_INFERENCE_DEBS"])
        package = "rockchip-npu-access"
        deb, = (deploy / package).glob(f"{package}_*_all.deb")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["dpkg-deb", "-R", deb, root], check=True)
            notice = (root / "usr/share/doc" / package / "copyright").read_text()
            self.assertIn("GPL-3.0-or-later", notice)
            rules = (root / "usr/lib/udev/rules.d/99-rkrobot-npu.rules").read_text()
            self.assertEqual(rules.count('DRIVERS=="RKNPU", GROUP="rknpu", MODE="0660"'), 2)
            self.assertIn("addgroup --system rknpu", (root / "DEBIAN/postinst").read_text())
            subprocess.run(["sh", "-n", root / "DEBIAN/postinst"], check=True)
            tool = root / "usr/bin/rkrobot-npu-info"
            self.assertTrue(os.access(tool, os.X_OK))
            # Query a private dpkg database. One runtime may be absent.
            status = root / "status"
            installed = {}
            for name in ("rockchip-rknn-runtime", "rockchip-rkllm"):
                runtime, = (deploy / name).glob(f"{name}_*_arm64.deb")
                version = subprocess.check_output(["dpkg-deb", "-f", runtime, "Version"],
                                                  text=True).strip()
                installed[name] = version
                with status.open("a") as f:
                    f.write(f"Package: {name}\nVersion: {version}\nArchitecture: arm64\n"
                            "Status: install ok installed\nMaintainer: Test <test@example.invalid>\n"
                            "Description: Test runtime\n\n")
                result = subprocess.run([tool, "--json"], env=dict(os.environ, DPKG_ADMINDIR=tmp),
                                        text=True, capture_output=True, timeout=5)
                self.assertTrue(result.stdout, result.stderr)
                report = json.loads(result.stdout)
                self.assertEqual(result.returncode, 0 if report["devices"] else 1)
                self.assertEqual(report["runtime_versions"], {"rockchip-rkllm": None, **installed})

    def test_inference(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            deploy = Path(os.environ["RF_INFERENCE_DEBS"])
            lib = root / "usr/lib/aarch64-linux-gnu"

            def extract(folder, name):
                debs = list(folder.glob(name + "_*_arm64.deb"))
                self.assertEqual(len(debs), 1, (folder, name, debs))
                subprocess.run(["dpkg-deb", "-x", debs[0], root], check=True)

            for name in """libc6 libgcc-s1 libstdc++6 libglib2.0-0t64 libffi8 libpcre2-8-0
                gstreamer1.0-plugins-base libgstreamer1.0-0 libgstreamer-plugins-base1.0-0 libgomp1 libssl3t64
                liborc-0.4-0t64 libdrm2 libunwind8 libdw1t64 libelf1t64 zlib1g liblzma5
                libbz2-1.0 libcap2 libzstd1 libmount1 libblkid1 libselinux1 libyaml-cpp0.8
                libglib2.0-dev libgstreamer1.0-dev libgstreamer-plugins-base1.0-dev
                libffi-dev libpcre2-dev libmount-dev libblkid-dev liborc-0.4-dev
                libunwind-dev libdw-dev libelf-dev zlib1g-dev libselinux1-dev libsepol-dev
                libzstd-dev liblzma-dev libdrm-dev libssl-dev libyaml-cpp-dev""".split():
                extract(Path(os.environ.get("RF_ARM64_DEPS", "cache/downloads/deb/ubuntu-noble")), name)
            for name in ("rockchip-rknn-runtime", "rockchip-rknn-dev", "rockchip-rkllm", "rockchip-rkllm-dev"):
                extract(deploy / name, name)
            for name in ("rockchip-rga-runtime", "rockchip-rga-dev"):
                extract(Path(os.environ.get("RF_RGA_DEBS", deploy)) / name, name)
            for filename, digest in (
                    ("librknnrt.so", "4b6cc575bedf8952b13db4b1190fa3b3d2ac213f00be774ff6ccd19d651970c0"),
                    ("librkllmrt.so", "bbcf28a8666b9fbf7361d6aad892b957920f6ea92400c074899b48f4c5b2c96f")):
                self.assertEqual(hashlib.sha256((lib / filename).read_bytes()).hexdigest(), digest)

            emu = ["qemu-aarch64-static", "-E", "LD_BIND_NOW=1", lib / "ld-linux-aarch64.so.1", "--inhibit-cache",
                   "--library-path", lib]
            env = dict(os.environ, GST_PLUGIN_SYSTEM_PATH_1_0="", GST_PLUGIN_PATH_1_0="",
                       GST_REGISTRY=str(root / "registry.bin"))
            self.platform = os.environ.get("RF_INFERENCE_PLATFORM", "rk3588")
            self.assertIn(self.platform, ("rk3576", "rk3588"))
            self.cores = 2 if self.platform == "rk3576" else 3
            soc = "rk3588s" if self.platform == "rk3588" else self.platform
            dt = root / "dt/sys/firmware/devicetree/base"
            dt.mkdir(parents=True)
            (dt / "compatible").write_bytes(f"vendor,board\0rockchip,{soc}\0".encode())
            emu[1:1] = ["-L", root / "dt"]
            camera = os.environ.get("RF_INFERENCE_CAMERA_DEBS")
            if camera:
                extract(Path(camera), "*/rkrobot-camera-dev")
            if src := os.environ.get("RF_INFERENCE_WORKTREE"):
                # Compile against the provider package. Keep the runtime absent
                # until the independent detector tests have completed.
                if not camera:
                    extract(deploy, "*/rkrobot-camera-dev")
                self.compile_candidates(root, lib, Path(src))
                subprocess.run([*emu, root / "rkrobot-yolo/tests/test-input-layout"], check=True, env=env)
            else:
                for name in ("rkrobot-yolo", "rkrobot-llm"):
                    deb, = (deploy / name).glob(f"{name}_*_arm64.deb")
                    fields = subprocess.check_output(["dpkg-deb", "--show",
                        "--showformat=${Package} ${Architecture}", deb], text=True)
                    self.assertEqual(fields, f"{name} arm64")
                    extract(deploy / name, name)
            for app, binary, artifact, runtime, dtype in (
                    ("rkrobot-yolo", "usr/bin/rkrobot-yolo", "model.rknn", "2.5.0", "fp16"),
                    ("rkrobot-llm", "opt/rkrobot-llm/bin/rkrobot-llm", "model.rkllm", "1.2.3", "w8a8")):
                with self.subTest(app=app):
                    preset = root / f"usr/lib/systemd/system-preset/20-{app}.preset"
                    self.assertIn(f"disable {app}.service", preset.read_text())
                    config = root / f"etc/{app}/config.yaml"
                    self.check_bundle(root, [*emu, root / binary, "--config", config, "--check"],
                                      env, artifact, runtime, dtype)

                    if variable := os.environ.get("RF_INFERENCE_" + dtype.upper()):
                        directory = Path(variable).resolve()
                        if directory.is_file():
                            subprocess.run(["dpkg-deb", "-x", directory, root], check=True)
                            directory = root / "usr/share/roboforge/models" / ("yolo" if dtype == "fp16" else "llm")
                        subprocess.run([*emu, root / binary, "--config", config, "--check",
                                        "--model-dir", directory], env=env, check=True, timeout=180)
            self.check_programs_offline(root, emu, env, extract)

    def compile_candidates(self, root, lib, src):
        (lib / "libc.so").write_text("GROUP ( libc.so.6 AS_NEEDED ( ld-linux-aarch64.so.1 ) )\n")
        (lib / "libstdc++.so").symlink_to("libstdc++.so.6")
        env = dict(os.environ, CXX="aarch64-linux-gnu-g++", PKG_CONFIG_PATH="",
                   CPPFLAGS=f"-I{root}/usr/include -I{root}/usr/include/aarch64-linux-gnu",
                   LDFLAGS=f"-L{lib} -Wl,-rpath-link,{lib}", PKG_CONFIG_SYSROOT_DIR=str(root),
                   PKG_CONFIG_ALLOW_SYSTEM_CFLAGS="1",
                   PKG_CONFIG_LIBDIR=f"{lib}/pkgconfig:{root}/usr/share/pkgconfig")
        for name in ("rkrobot-yolo", "rkrobot-llm"):
            shutil.copytree(src / name, root / name, ignore=shutil.ignore_patterns(".git"))
            subprocess.run(["make", "-j3", "install", f"DESTDIR={root}"], env=env,
                           cwd=root / name, check=True)
        subprocess.run(["make", "test-input-layout"], env=env, cwd=root / "rkrobot-yolo/tests", check=True)
        headers = root / "native"
        headers.mkdir()
        shutil.copy(root / "usr/include/rkllm.h", headers)
        subprocess.run(["make", "-f", "debian/rules", "override_dh_auto_test"],
                       env=dict(os.environ, CPLUS_INCLUDE_PATH=str(headers)), cwd=root / "rkrobot-llm",
                       check=True)

    def check_bundle(self, root, command, env, artifact, runtime, dtype):
        bundle = root / (artifact + "-fixture")
        bundle.mkdir()
        payload = bundle / artifact
        manifest = bundle / "manifest.json"
        data = dict(model="fixture", platform=self.platform, dtype=dtype, runtime=runtime, npu_cores=1,
                    artifacts={artifact: dict(bytes=3, sha256=hashlib.sha256(b"abc").hexdigest())})
        if artifact == "model.rknn":
            data.update(format="xywh-class-scores", labels=["test"])

        def verify(ok, **overrides):
            manifest.write_text(json.dumps(dict(data, **overrides)))
            result = subprocess.run([*command, "--model-dir", bundle], text=True, capture_output=True,
                                    env=env, timeout=12)
            self.assertEqual(result.returncode, 0 if ok else 1, result)
            if ok:
                self.assertIn("Verified", result.stdout)
            else:
                self.assertTrue(result.stderr, result)

        verify(False)
        payload.write_bytes(b"abc")
        verify(True)
        verify(False, platform="other")
        verify(False, platform="rk3588" if self.platform == "rk3576" else "rk3576")
        verify(False, npu_cores=self.cores + 1)
        verify(False, runtime="wrong")
        verify(False, npu_cores=0)
        if artifact == "model.rknn":
            verify(False, labels=[])
            verify(False, format="unsupported")
        else:
            verify(False, dtype="")
        payload.write_bytes(b"a")
        verify(False)
        payload.write_bytes(b"abd")
        verify(False)
        payload.write_bytes(b"abc")
        verify(True)

    def check_programs_offline(self, root, emu, env, extract):
        stub = root / "fixture.so"
        subprocess.run(["aarch64-linux-gnu-g++", "-std=c++17", "-shared", "-fPIC", "-Wall",
                        "-Werror", "-I" + str(root / "usr/include"), f"-DEXPECTED_CORE=RKNN_NPU_CORE_{self.cores - 1}",
                        "tests/inference/fixture.cpp",
                        "-o", stub], check=True)
        guest = [*emu, "--preload", stub]
        ppm = root / "red.ppm"
        ppm.write_bytes(b"P6\n640 416\n255\n" + b"\xff\0\0" * (640 * 416))
        yolo = [*guest, root / "usr/bin/rkrobot-yolo", "--config"]
        default = root / "etc/rkrobot-yolo/config.yaml"
        detect = [*yolo, default, "--model-dir", root / "model.rknn-fixture", "--image", ppm]
        custom = root / "custom.yaml"
        custom.write_text("input: {frame_stride: 1, pipeline: videotestsrc}\n")
        for config, stride, configured in ((default, 2, 0), (custom, 1, 1)):
            settings = subprocess.check_output([*yolo, config, "--print-config"], text=True,
                                               env=env, timeout=15).splitlines()
            self.assertIn(f"frame_stride={stride}", settings)
            self.assertIn(f"pipeline_configured={configured}", settings)
            self.assertIn(f"core={self.cores - 1}", settings)
        invalid = subprocess.run([*detect, "--core", str(self.cores)], text=True, env=env,
                                 capture_output=True, timeout=15)
        self.assertEqual(invalid.returncode, 1)
        self.assertTrue(invalid.stderr)
        result = subprocess.check_output(detect, text=True, env=env, timeout=15)
        self.assertEqual(json.loads(result)["detections"], [
            {"class": "test", "score": 0.875, "xyxy": [80, 90, 120, 150]}])
        video = [*detect[:-2], "--pipeline",
                 "videotestsrc pattern=red num-buffers=1 ! video/x-raw,format=RGB,width=640,height=416"]
        gst = dict(env, GST_REGISTRY_FORK="no", GST_PLUGIN_PATH_1_0=str(root / "usr/lib/aarch64-linux-gnu/gstreamer-1.0"))
        frame = json.loads(subprocess.check_output(video, text=True, env=gst, timeout=25))
        self.assertEqual(frame["detections"], json.loads(result)["detections"])
        self.assertEqual(frame["pts_ns"], "0")
        self.assertNotIn("frame_id", frame)
        self.assertEqual(frame["timestamp_origin"], "unknown")
        # A burst may overrun the one-frame appsink. The last selected frame
        # must survive EOS with its own input index, original offset and PTS.
        for stride, last in ((1, 7), (2, 6)):
            burst = [*video[:-1], video[-1].replace("num-buffers=1", "num-buffers=8")
                     + ",framerate=10/1", "--frame-stride", str(stride)]
            rows = [json.loads(line) for line in subprocess.check_output(
                burst, text=True, env=gst, timeout=25).splitlines()]
            indices = [int(row["seq"]) for row in rows]
            self.assertEqual(indices, sorted(set(indices)))
            self.assertEqual(indices[-1], last)
            for row, index in zip(rows, indices):
                self.assertEqual(index % stride, 0)
                self.assertEqual(int(row["offset"]), index)
                self.assertEqual(int(row["pts_ns"]), index * 100000000)
        # The unmodified binary must pass all generic cases without camera libraries.
        if camera := os.environ.get("RF_INFERENCE_CAMERA_DEBS"):
            extract(Path(camera), "*/librkrobot-camera-api3")
            lib = root / "usr/lib/aarch64-linux-gnu"
            extra = root / "metadata.so"
            subprocess.run(["aarch64-linux-gnu-g++", "-std=c++17", "-shared", "-fPIC",
                            "-I" + str(root / "usr/include"), "-I" + str(root / "usr/include/gstreamer-1.0"),
                            "-I" + str(root / "usr/include/glib-2.0"), "-I" + str(lib / "glib-2.0/include"),
                            "tests/inference/metadata.cpp", "-L" + str(lib), "-lrkrobot-camera-api",
                            "-o", extra], check=True)
            annotated = [str(stub) + ":" + str(extra) if arg == stub else arg for arg in video]
            enriched = json.loads(subprocess.check_output(annotated, text=True, env=gst, timeout=25))
            self.assertEqual(enriched["detections"], frame["detections"])
            self.assertEqual(enriched["frame_id"], "9007199254740993")
            self.assertEqual(enriched["timestamp_ns"], "500")
            self.assertEqual(enriched["stream_epoch"], "epoch")
            self.assertEqual(enriched["sensor"]["imu"], [[111, 1, 2, -3, -4, 5, 6]])
        ppm.write_bytes(b"P6\n640 416\n255\n")
        result = subprocess.run(detect, capture_output=True, text=True, env=env, timeout=15)
        self.assertEqual(result.returncode, 1)
        self.assertIn("truncated", result.stderr)
        cfg = root / "llm.yaml"
        path = root / "test.sock"
        config = (root / "etc/rkrobot-llm/config.yaml").read_text()
        cfg.write_text(config.replace("/run/rkrobot/llm/llm.sock", str(path)))
        server = [*guest, root / "opt/rkrobot-llm/bin/rkrobot-llm", "--config", cfg,
                  "--model-dir", root / "model.rkllm-fixture"]
        demo = [*emu, root / "opt/rkrobot-llm/bin/rkrobot-llm-demo", "--config", cfg]

        def request(**options):
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as stream:
                stream.settimeout(5)
                stream.connect(str(path))
                body = json.dumps(dict(messages=[dict(role="user", content="Hi")], **options))
                stream.sendall(("POST /v1/chat/completions HTTP/1.1\r\nHost: local\r\n"
                                f"Content-Length: {len(body)}\r\n\r\n{body}").encode())
                response = http.client.HTTPResponse(stream)
                response.begin()
                return response.status, json.loads(response.read())

        with subprocess.Popen(server, env=env) as process:
            try:
                for _ in range(150):
                    if path.is_socket() or process.poll() is not None:
                        break
                    time.sleep(0.02)
                self.assertTrue(path.is_socket())
                status = subprocess.check_output([*demo, "status"], env=env, text=True, timeout=8)
                self.assertIn("fixture", status)
                for options in (dict(stream=True), dict(max_tokens=1), dict(model="wrong")):
                    self.assertEqual(request(**options)[0], 400)
                rc, answer = request(model="fixture")
                self.assertEqual(rc, 200)
                self.assertEqual(answer["choices"][0]["message"]["content"], "fixture response")
                result = subprocess.check_output([*demo, "chat", "Hi"], env=env, text=True, timeout=8)
                self.assertIn("fixture response", result)
            finally:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    raise
        self.assertEqual(process.returncode, 0)
        self.assertFalse(path.exists())
