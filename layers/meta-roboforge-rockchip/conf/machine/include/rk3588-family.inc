# SPDX-License-Identifier: GPL-3.0-or-later
DISTRO_ARCH = "arm64"
MACHINEOVERRIDES =. "rk3588:"
RF_SOC_FAMILY = "rk3588"
EXPAND_FSTYPES = "ext4"
RF_MEDIA_CODEC = "librockchip-mpp1"
RF_MEDIA_PROCESSING = "rockchip-rga-runtime"
RF_MEDIA_GST = "gstreamer1.0-rockchip1"

# systemd-sysv is already part of the headless product.
IMAGE_PREINSTALL:rk3588 = "initramfs-tools"
RF_LINUX_REV = "008bd5ef4fac29e3bfda2beff9ac4c4e3ef4125c"
RF_UBOOT_REV = "62664149589378c247895ec8ab3d2db9e7439e57"
KERNEL_DEFCONFIG = "rockchip_linux_defconfig"
PREFERRED_PROVIDER_virtual/kernel = "linux-rockchip"
PREFERRED_PROVIDER_virtual/bootloader = "u-boot-rockchip"
# The package suffix must match make kernelrelease, including LOCALVERSION.
RF_KERNEL_SERIES ?= "6.12"
RF_KERNEL_VERSION = "6.12.69"
RF_KERNEL_FLAVOUR = "rf-${RF_SOC_FAMILY}"
# Ubuntu assigns "generic" after the machine has been parsed.
KERNEL_NAME:forcevariable = "${RF_KERNEL_VERSION}-${RF_KERNEL_FLAVOUR}-${RF_KERNEL_PROFILE}"
KERNEL_FILE = "vmlinuz"
RF_BOARD_ID ?= "${MACHINE}"
RF_KERNEL_META = "linux-rf-${RF_BOARD_ID}-${RF_KERNEL_SERIES}-${RF_KERNEL_PROFILE}"

RF_DTB_PACKAGE = "linux-dtb-${RF_BOARD_ID}-${KERNEL_NAME}"
RF_DTB_ROOT = "/usr/lib/linux-image-${KERNEL_NAME}"
# Non-disk fixtures install the pair directly. Disk products use the metapackage.
IMAGE_INSTALL:append = "${@bb.utils.contains('IMAGE_FSTYPES', 'wic', '', ' ' + d.getVar('RF_DTB_PACKAGE'), d)}"

RF_RKBIN_PACKAGE = "rkbin-rk3588"
U_BOOT_BIN = "all"
U_BOOT_BIN_INSTALL = "idbloader.img u-boot.itb"
U_BOOT_EXTRA_BUILDARGS = "ROCKCHIP_TPL=/usr/lib/rkbin/rk3588/ddr.bin BL31=/usr/lib/rkbin/rk3588/bl31.elf"
IMAGER_INSTALL:wic += "u-boot-${MACHINE}"
IMAGER_BUILD_DEPS:wic += "u-boot-rockchip"
