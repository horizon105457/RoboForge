# SPDX-License-Identifier: GPL-3.0-or-later
require conf/machine/include/rk3588s.inc
require conf/machine/include/rockchip-board.inc

MACHINEOVERRIDES =. "orangepi-cm5:"
RF_SOM = "orangepi-cm5"
MACHINE_SERIAL = "ttyFIQ0"
BAUDRATE_TTY = "1500000"
U_BOOT_CONFIG = "orangepi-cm5-rk3588s_defconfig"
RF_UBOOT_POLICY ??= "standard"
RF_UBOOT_PATCHES = "file://0003-cm5-sd-extlinux.patch"
RF_DTS_SRC = "file://cm5-core"
RF_DTS_FILES = "cm5-core/*.dtsi"
RF_DTS_COPYRIGHT = "cm5-core/GPL-2.0.txt"
DTB_FILES = "rockchip/${RF_BSP_VARIANT}/${RF_BOARD_DTS}.dtb"

IMAGE_FSTYPES ?= "tar"
RF_SPLIT_BOOT ??= "0"
WKS_FILE = "${@'rockchip-sdmmc.wks.in' if d.getVar('RF_SPLIT_BOOT') == '1' else 'rockchip-emmc.wks.in'}"
RF_ROOT_PARTUUID ?= "e675ccd6-f78e-50ca-a6db-bb961763f744"
IMAGE_CLASSES += "${@bb.utils.contains('IMAGE_FSTYPES', 'wic', 'rockchip-extlinux', '', d)}"

# Default for optional USB adapters. Board layers select their own firmware.
RF_WIFI_FIRMWARE ??= "linux-firmware-realtek"
IMAGE_PREINSTALL:append = "${@' ' + d.getVar('RF_WIFI_FIRMWARE') if d.getVar('RF_WIFI') == '1' else ''}"
RF_DEVICE_GROUPS:append = " dialout video render audio"

# The package and the boot arguments describe the same CM5 CPU partition.
RF_RT_PACKAGE = "roboforge-cm5-realtime"
RF_RT_BOOT = "nohz_full=6-7 irqaffinity=0-5 isolcpus=managed_irq,6-7"
