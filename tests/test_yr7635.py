# SPDX-License-Identifier: GPL-3.0-or-later
"""Check the combined loader and split BOOT contract without creating images."""
import io
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
import uuid

from scripts.product import ROOT, resolve
import verify_sdmmc as verify


BOARD = verify.YR7635
CM5 = "orangepi-cm5-base"
WIC = ROOT / "layers/meta-roboforge-rockchip/wic"


def entries(*parts):
    # Only the GPT entries used by the verifier, with distinct partition IDs.
    data = bytearray(1024 + 128 * len(parts))
    for i, (label, start, size, flags) in enumerate(parts):
        offset = 1024 + 128 * i
        struct.pack_into("<16sQQQ72s", data, offset + 16, uuid.UUID(int=i + 1).bytes_le,
                         start * 2048, (start + size) * 2048 - 1, flags, label.encode("utf-16le"))
    return io.BytesIO(data)


class YR7635(unittest.TestCase):
    def test_selection(self):
        kas, cfg = resolve(ROOT / "tests/fixtures/recipes/yr7635-main-v20.yml")
        self.assertEqual(kas, "kas/yr7635.yml")
        self.assertEqual(cfg["target"], "roboforge-rootfs")
        header = cfg["local_conf_header"]["zz_rf_product"]
        partuuid = uuid.UUID(header.split('RF_ROOT_PARTUUID = "')[1].split('"')[0])
        self.assertEqual(partuuid.version, 5)
        for key, value in {"IMAGE_FSTYPES": "wic", "RF_ROOT_PARTUUID": partuuid,
                           "RF_SPLIT_BOOT": 1, "RF_KERNEL_PROFILE": "standard",
                           "RF_FEATURES": "", "RF_NETWORK": 0, "RF_SSH": 0}.items():
            self.assertIn(f'{key} = "{value}"', header)

    def test_shared_cpu_boot(self):
        args = "rootwait rw console=tty0 console=ttyFIQ0,1500000n8"
        verify.check_shared_cpus(args)
        for setting in ("isolcpus=managed_irq,6-7", "nohz_full=6-7", "irqaffinity=0-5"):
            with self.assertRaisesRegex(ValueError, "CPU partition"):
                verify.check_shared_cpus(args + " " + setting)

    def test_cpu_policy_requires_matching_package_and_boot(self):
        config = "\n".join(f"CONFIG_{key}=y" for key in ("NO_HZ_FULL", "RCU_NOCB_CPU", "CPU_ISOLATION", "CPUSETS"))
        menu = "earlycon=uart8250,mmio32,0x2ad40000 nohz_full=6-7 irqaffinity=0-5 isolcpus=managed_irq,6-7"
        package = {"roboforge-rk3576-realtime"}
        files = b"CPUAffinity=0-5 AllowedCPUs=6-7 AllowedCPUs=0-5 workqueue/cpumask - - - - 3f"
        with patch.object(verify, "inspect", return_value=files) as inspect:
            verify.check_cpu_policy(None, package, config, menu, BOARD)
            for pkgs, boot in ((set(), menu), ({"roboforge-cm5-realtime"}, menu), (package, "console=ttyFIQ0")):
                with self.assertRaises(ValueError):
                    verify.check_cpu_policy(None, pkgs, config, boot, BOARD)
            inspect.return_value = files + b" cpufreq/policy6"
            with self.assertRaisesRegex(ValueError, "unexpected CPU tuning"):
                verify.check_cpu_policy(None, package, config, menu, BOARD)

    def test_wic_loader_and_filesystems(self):
        def layout(name):
            lines = (WIC / name).read_text().splitlines()
            return [line for line in lines if line and not line.startswith("#")]

        loader, *filesystems = layout("rockchip-combined.wks.in")
        self.assertEqual(filesystems, layout("rockchip-sdmmc.wks.in")[2:])
        self.assertIn('file=/usr/lib/u-boot/${MACHINE}/u-boot-rockchip.bin', loader)
        self.assertIn("--no-table --offset 32K --fixed-size 16352K", loader)
        boot, root = ("BOOT", 16, 256, 4), ("ROOTFS", 272, 512, 0)
        uboot = ("UBOOT", 8, 8, 0)
        _, _, loaders = verify.boot_layout(entries(boot, root), BOARD)
        self.assertEqual(loaders, [("u-boot-rockchip.bin", 32768, 16 << 20)])
        self.assertEqual(len(verify.boot_layout(entries(uboot, boot, root), CM5)[2]), 2)
        for machine, parts in [(BOARD, (uboot, boot, root)), (CM5, (boot, root)),
                               (BOARD, (("BOOT", 8, 256, 4), root)),
                               (BOARD, (boot, ("ROOTFS", 272, 512, 4)))]:
            with self.subTest(parts=parts), self.assertRaises(ValueError):
                verify.boot_layout(entries(*parts), machine)

    def test_raw_copy_bounds(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "loader"
            path.write_bytes(b"abc")
            verify.check_loader(io.BytesIO(b"00abc"), path.parent, [("loader", 2, 5)])
            for start, end in [(1, 5), (2, 4)]:
                with self.assertRaises(ValueError):
                    verify.check_loader(io.BytesIO(b"00abc"), path.parent, [("loader", start, end)])

    def test_unattended_emmc(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / BOARD
            folder.mkdir()
            path = folder / "u-boot-rockchip.bin"
            loaders = [(path.name, 0, 128)]
            data = b"\0bootdelay=-2\0bootcmd=bootflow scan -bG mmc0\0"
            path.write_bytes(data)
            verify.check_loader(io.BytesIO(data), folder, loaders)
            for wrong in (data.replace(b"-2", b"2"), data.replace(b"mmc0", b"mmc1")):
                path.write_bytes(wrong)
                with self.assertRaises(ValueError):
                    verify.check_loader(io.BytesIO(wrong), folder, loaders)

    def test_npu_requires_explicit_selection(self):
        packages = {"rockchip-npu-access", "rockchip-rknn-runtime"}
        info = dict(requested_packages=sorted(packages), model_platform="rk3576")
        config = "\n".join(f"CONFIG_{key}=y" for key in
                           ("ROCKCHIP_RKNPU", "ROCKCHIP_RKNPU_DRM_GEM", "ROCKCHIP_IOMMU", "DMA_SHARED_BUFFER"))
        rules = b'DRIVERS=="RKNPU", GROUP="rknpu", MODE="0660"\n' * 2
        with patch.object(verify, "inspect", side_effect=lambda _, cmd: b"rknpu:x:" if "group" in cmd else rules):
            verify.check_yr7635_packages(None, packages, info, config)
            for record, installed in (({}, packages), (dict(info, model_platform="rk3588"), packages),
                                      (info, packages | {"rkrobot-yolo"}), (info, packages | {"rockchip-rkaiq"})):
                with self.assertRaises(ValueError):
                    verify.check_yr7635_packages(None, installed, record, config)

    def test_media_requires_both_drivers(self):
        packages = {"librockchip-mpp1", "rockchip-rga-runtime", "gstreamer1.0-rockchip1"}
        record = dict(requested_packages=sorted(packages))
        config = "\n".join(f"CONFIG_{key}=y" for key in
                           ("ROCKCHIP_MULTI_RGA", "ROCKCHIP_IOMMU", "DMA_SHARED_BUFFER",
                            "ROCKCHIP_MPP_SERVICE", "ROCKCHIP_MPP_RKVENC2", "ROCKCHIP_MPP_RKVDEC2"))
        verify.check_yr7635_packages(None, packages, record, config)
        for missing in config.splitlines():
            with self.assertRaises(ValueError):
                verify.check_yr7635_packages(None, packages, record, config.replace(missing, ""))
        with self.assertRaises(ValueError):
            verify.check_yr7635_packages(None, packages, {}, config)

    def test_generic_camera_without_isp_or_rga(self):
        camera = {"rk-camio", "rk-camio-preview", "rkrobot-camera-dev"}
        packages = camera | {"gstreamer1.0-rkrobot-unixfd", "librkrobot-camera-api3"}
        info = dict(requested_packages=sorted(camera))
        verify.check_yr7635_packages(None, packages, info, "")
        for bad in ("rk-camio-full", "rk-camio-rga", "rk-camio-csi-isp30", "camera-iq-ov13855"):
            with self.assertRaises(ValueError):
                verify.check_yr7635_packages(None, packages | {bad}, info, "")
        for missing in packages:
            with self.assertRaises(ValueError):
                verify.check_yr7635_packages(None, packages - {missing}, info, "")
        with self.assertRaises(ValueError):
            verify.check_yr7635_packages(None, packages, {}, "")

    def test_declared_accelerators_and_full_camera(self):
        apps = {"rkrobot-yolo", "rkrobot-llm"}
        media = {"librockchip-mpp1", "rockchip-rga-runtime", "gstreamer1.0-rockchip1"}
        npu = {"rockchip-npu-access", "rockchip-rknn-runtime", "rockchip-rkllm"}
        requested = apps | media | npu | {"rk-camio-full"}
        installed = requested | {"rk-camio", "rk-camio-preview", "rkrobot-scam-source", "rk-camio-rga",
                                 "rk-camio-csi-isp39", "rockchip-rkaiq-isp39-runtime", "gstreamer1.0-rkrobot-unixfd"}
        info = dict(requested_packages=sorted(requested), model_platform="rk3576")
        config = "\n".join(f"CONFIG_{key}=y" for key in (
            "ROCKCHIP_RKNPU", "ROCKCHIP_RKNPU_DRM_GEM", "ROCKCHIP_IOMMU", "DMA_SHARED_BUFFER",
            "ROCKCHIP_MULTI_RGA", "ROCKCHIP_MPP_SERVICE", "ROCKCHIP_MPP_RKVENC2", "ROCKCHIP_MPP_RKVDEC2",
            "MEDIA_CONTROLLER", "VIDEO_V4L2_SUBDEV_API", "PHY_ROCKCHIP_CSI2_DPHY",
            "PHY_ROCKCHIP_SAMSUNG_DCPHY", "VIDEO_ROCKCHIP_CIF", "VIDEO_ROCKCHIP_ISP",
            "VIDEO_ROCKCHIP_ISP_VERSION_V39", "VIDEO_ROCKCHIP_VPSS", "VIDEO_ROCKCHIP_VPSS_V10"))
        rules = b'DRIVERS=="RKNPU", GROUP="rknpu", MODE="0660"\n' * 2
        with patch.object(verify, "inspect", side_effect=lambda _, cmd: b"rknpu:x:" if "group" in cmd else rules):
            verify.check_yr7635_packages(None, installed, info, config)
            for missing in config.splitlines():
                with self.subTest(missing=missing), self.assertRaises(ValueError):
                    verify.check_yr7635_packages(None, installed, info, config.replace(missing, ""))
            for name in installed:
                with self.assertRaises(ValueError):
                    verify.check_yr7635_packages(None, installed - {name}, info, config)
            for bad in ("rk-camio-csi-isp30", "rockchip-rkaiq-runtime", "camera-iq-ov13855", "rkrobot-yolo-model"):
                with self.assertRaises(ValueError):
                    verify.check_yr7635_packages(None, installed | {bad}, info, config)
            for name in apps | {"rk-camio-full"}:
                with self.assertRaises(ValueError):
                    record = dict(info, requested_packages=sorted(requested - {name}))
                    verify.check_yr7635_packages(None, installed, record, config)

    def test_board_record_and_menu(self):
        for profile in ("standard", "rt"):
            rel = "6.12.69-rf-rk3576-" + profile
            tree = "rk3576-yr7635-main-v20.dtb"
            info = dict(verify.YR_CORE, dtb=tree, bsp_variant="main-v20",
                        kernel_profile=profile, boot_policy="emmc")
            verify.check_board_metadata(info, BOARD, "main-v20", profile)
            for wrong in (dict(info, soc="rk3588s"), dict(info, boot_policy="debug"), {"dtb": tree}):
                with self.assertRaises(ValueError):
                    verify.check_board_metadata(wrong, BOARD, "main-v20", profile)
            menu = f"""default l0
prompt 0
timeout 0
label l0
 linux /vmlinuz-{rel}
 initrd /initrd.img-{rel}
 fdt /dtb/{rel}/rockchip/{tree}
 append root=PARTUUID=test rootwait rw console=ttyFIQ0,1500000n8 earlycon=uart8250,mmio32,0x2ad40000
"""
            self.assertEqual(verify.boot_paths(menu, "test", BOARD)[0], rel)
            for old, new in [("/dtb/", "/boot/dtb/"), (tree, "base/" + tree),
                             ("0x2ad40000", "0x0"), ("rootwait", ""), ("rw ", "ro "),
                             ("ttyFIQ0", "ttyS0"), ("PARTUUID=test", "PARTUUID=bad"),
                             ("prompt 0", "prompt 1"), ("timeout 0", "timeout 10"),
                             ("prompt 0", "prompt 0\nmenu title Interrupt")]:
                with self.assertRaises(ValueError):
                    verify.boot_paths(menu.replace(old, new), "test", BOARD)
