# SPDX-License-Identifier: GPL-3.0-or-later
# Common package inputs. The board selects boot policy and disk layout.
RF_UBOOT_REV = "127a42c7257a6ffbbd1575ed1cbaa8f5408a44b3"
RF_RKBIN_PACKAGE = "rkbin-rk3576"
U_BOOT_CONFIG = "generic-rk3576_defconfig"
U_BOOT_BIN = "all"
U_BOOT_BIN_INSTALL = "u-boot-rockchip.bin"
U_BOOT_EXTRA_BUILDARGS = "ROCKCHIP_TPL=/usr/lib/rkbin/rk3576/ddr.bin BL31=/usr/lib/rkbin/rk3576/bl31.elf"
