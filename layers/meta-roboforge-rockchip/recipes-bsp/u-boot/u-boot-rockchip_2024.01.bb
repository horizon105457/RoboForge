# SPDX-License-Identifier: GPL-3.0-or-later
DESCRIPTION = "Rockchip SPL and U-Boot for ${MACHINE}"
LICENSE = "GPL-2.0-or-later"
COMPATIBLE_MACHINE = "^rk3588$"
inherit u-boot
PROVIDES += "virtual/bootloader"

RF_UBOOT_URI ?= "git://github.com/horizon105457/u-boot.git;protocol=https;branch=rk35xx-cm5"
SRC_URI:prepend = "${RF_UBOOT_URI} "
SRCREV = "62664149589378c247895ec8ab3d2db9e7439e57"
SRC_URI += "file://0002-native-spll-init.patch ${RF_UBOOT_PATCHES}"
S = "${WORKDIR}/git"
MAINTAINER = "RoboForge Build <build@roboforge.invalid>"
PR = "r6"
CHANGELOG_V = "${PV}+rf${PR}+${RF_UBOOT_POLICY}"

# Map a closed set of policies to the compiled environment. The bootflow
# command needs full argument support for -b (boot), -G (skip global boot
# methods) and -l (list candidates during bring-up).
python () {
    policies = {
        "standard":   ("0",  "mmc1 mmc0 nvme scsi usb", "-bG"),
        "unattended": ("-2", "mmc1 mmc0", "-bG"),
        "debug":      ("1",  "mmc1 mmc0 nvme scsi usb pxe dhcp spi", "-lb"),
    }
    policy = d.getVar("RF_UBOOT_POLICY")
    if policy not in policies:
        bb.fatal("Unknown RF_UBOOT_POLICY")
    delay, targets, flags = policies[policy]
    d.setVar("RF_BOOTDELAY", delay)
    d.setVar("RF_BOOT_TARGETS", targets)
    d.setVar("RF_BOOTFLOW_FLAGS", flags)
}

do_prepare_build:prepend() {
    "${S}/scripts/config" --file "${S}/configs/${U_BOOT_CONFIG}" \
        --enable BOOTSTD_FULL --enable CMD_BOOTFLOW_FULL \
        --set-val BOOTDELAY "${RF_BOOTDELAY}" \
        --set-str BOOTCOMMAND "bootflow scan ${RF_BOOTFLOW_FLAGS}"
    header="${S}/include/configs/rockchip-common.h"
    sed -i 's/^#define BOOT_TARGETS[[:space:]].*/#define BOOT_TARGETS "${RF_BOOT_TARGETS}"/' "$header"
    grep -Fxq '#define BOOT_TARGETS "${RF_BOOT_TARGETS}"' "$header"
}

DEPENDS += "${RF_RKBIN_PACKAGE}"
DEBIAN_BUILD_DEPENDS .= ", ${RF_RKBIN_PACKAGE}, python3-dev:native, python3-setuptools, swig, libssl-dev:native, libssl-dev, python3-pyelftools"
