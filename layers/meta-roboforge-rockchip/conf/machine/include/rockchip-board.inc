# SPDX-License-Identifier: GPL-3.0-or-later
# Only complete machines pair the kernel with a DTB and a bootloader.
EXPAND_FSTYPES = "ext4"
IMAGE_PREINSTALL:rockchip = "initramfs-tools"
RF_DEVICE_GROUPS:append = " dialout video render audio"
RF_BOARD_ID ?= "${MACHINE}"
RF_KERNEL_META = "linux-rf-${RF_BOARD_ID}-${RF_KERNEL_SERIES}-${RF_KERNEL_PROFILE}"

RF_DTB_PACKAGE = "linux-dtb-${RF_BOARD_ID}-${KERNEL_NAME}"
RF_DTB_ROOT = "/usr/lib/linux-image-${KERNEL_NAME}"
# Non-disk fixtures install the pair directly. Disk products use the metapackage.
IMAGE_INSTALL:append = "${@bb.utils.contains('IMAGE_FSTYPES', 'wic', '', ' ' + d.getVar('RF_DTB_PACKAGE'), d)}"

IMAGER_INSTALL:wic += "u-boot-${MACHINE}"
IMAGER_BUILD_DEPS:wic += "u-boot-rockchip"
