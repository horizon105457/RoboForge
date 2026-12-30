# SPDX-License-Identifier: GPL-3.0-or-later
DESCRIPTION = "Rockchip SPL and U-Boot for ${MACHINE}"
LICENSE = "GPL-2.0-or-later"
inherit u-boot
PROVIDES += "virtual/bootloader"
SRC_URI:prepend = "${RF_UBOOT_URI} "
SRCREV = "${RF_UBOOT_REV}"
S = "${WORKDIR}/git"
MAINTAINER = "RoboForge Build <build@roboforge.invalid>"
DEPENDS += "${RF_RKBIN_PACKAGE}"
DEBIAN_BUILD_DEPENDS .= ", ${RF_RKBIN_PACKAGE}, python3-dev:native, python3-setuptools, swig, libssl-dev:native, libssl-dev, python3-pyelftools"
