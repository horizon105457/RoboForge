# SPDX-License-Identifier: GPL-3.0-or-later
require conf/machine/include/rockchip-common.inc
MACHINEOVERRIDES =. "rk3588:"
RF_SOC_FAMILY = "rk3588"
RF_MEDIA_CODEC = "librockchip-mpp1"
RF_MEDIA_PROCESSING = "rockchip-rga-runtime"
RF_MEDIA_GST = "gstreamer1.0-rockchip1"
RF_MEDIA_PROCESSING_DEV = "rockchip-rga-dev"
RF_GPU_STACK = "panthor"
RF_NPU_STACK = "rknpu2"
RF_MODEL_PLATFORM = "rk3588"
RF_ISP = "isp30"
MACHINEOVERRIDES =. "${RF_GPU_STACK}:${RF_NPU_STACK}:"

RF_UBOOT_REV = "62664149589378c247895ec8ab3d2db9e7439e57"
PREFERRED_PROVIDER_virtual/bootloader = "u-boot-rockchip"
# Upstream never shipped these two CM5 inputs in a single tree.
RF_RKBIN_DDR_REV = "f7f31661c5743f85379e45da76913a0563a73597"
RF_RKBIN_BL31_REV = "b95a8e92903079e7ddf1ef43e4bac22d73c2d20a"
RF_RKBIN_PACKAGE = "rkbin-rk3588"
U_BOOT_BIN = "all"
U_BOOT_BIN_INSTALL = "idbloader.img u-boot.itb"
U_BOOT_EXTRA_BUILDARGS = "ROCKCHIP_TPL=/usr/lib/rkbin/rk3588/ddr.bin BL31=/usr/lib/rkbin/rk3588/bl31.elf"
