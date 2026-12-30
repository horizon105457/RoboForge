# SPDX-License-Identifier: GPL-3.0-or-later
# Board policy belongs to the selected BSP.
require u-boot-rockchip.inc
COMPATIBLE_MACHINE = "^rk3576-soc$"
RF_UBOOT_URI ?= "git://github.com/u-boot/u-boot.git;protocol=https;branch=master"
# Binman and the Python build tools run on the build host.
DEBIAN_BUILD_DEPENDS .= ", python3-setuptools-scm:native, python3-packaging:native, python3-cryptography:native"
# Isar builds mkeficapsule for the host and again in CROSS_BUILD_TOOLS.
DEBIAN_BUILD_DEPENDS .= ", libgnutls28-dev:native, libgnutls28-dev"
PR = "r2"
CHANGELOG_V = "${PV}+rf${PR}"
