# SPDX-License-Identifier: GPL-3.0-or-later
# Upstream compile target only. No carrier-specific boot policy.
require u-boot-rockchip.inc
COMPATIBLE_MACHINE = "^rk3576-soc$"
RF_UBOOT_URI ?= "git://github.com/u-boot/u-boot.git;protocol=https;branch=master"
DEBIAN_BUILD_DEPENDS .= ", python3-setuptools-scm, python3-packaging, python3-cryptography, libgnutls28-dev:native"
PR = "r1"
CHANGELOG_V = "${PV}+rf${PR}"
