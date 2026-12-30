# SPDX-License-Identifier: GPL-3.0-or-later
require conf/machine/include/rockchip-common.inc
MACHINEOVERRIDES =. "rk3588:"
RF_SOC_FAMILY = "rk3588"
RF_MEDIA_CODEC = "librockchip-mpp1"
RF_MEDIA_PROCESSING = "rockchip-rga-runtime"
RF_MEDIA_GST = "gstreamer1.0-rockchip1"

RF_LINUX_REV = "008bd5ef4fac29e3bfda2beff9ac4c4e3ef4125c"
RF_UBOOT_REV = "62664149589378c247895ec8ab3d2db9e7439e57"
PREFERRED_PROVIDER_virtual/bootloader = "u-boot-rockchip"
RF_RKBIN_PACKAGE = "rkbin-rk3588"
U_BOOT_BIN = "all"
U_BOOT_BIN_INSTALL = "idbloader.img u-boot.itb"
U_BOOT_EXTRA_BUILDARGS = "ROCKCHIP_TPL=/usr/lib/rkbin/rk3588/ddr.bin BL31=/usr/lib/rkbin/rk3588/bl31.elf"
