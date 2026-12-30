# SPDX-License-Identifier: GPL-3.0-or-later
DESCRIPTION = "Kernel and device tree for ${RF_BOARD_ID} (${RF_KERNEL_PROFILE})"
LICENSE = "GPL-3.0-or-later"
COMPATIBLE_MACHINE = "^rk3588$"
inherit dpkg-raw

PN = "${RF_KERNEL_META}"
PROVIDES += "linux-rockchip-meta"
PV = "${RF_KERNEL_VERSION}"
require rockchip-source.inc
PR = "r2"
CHANGELOG_V = "${PV}+rf${PR}"
MAINTAINER = "RoboForge Build <build@roboforge.invalid>"
DEBIAN_COMPAT = "13"
DEBIAN_SECTION = "metapackages"
DEPENDS += "${RF_DTB_PACKAGE} linux-image-${KERNEL_NAME}"
DEBIAN_DEPENDS = "${RF_DTB_PACKAGE}, linux-image-${KERNEL_NAME}, initramfs-tools, u-boot-menu"
# Do not carry the tested userspace ABI across an unreviewed kernel update.
DEBIAN_PROVIDES = "roboforge-board-boot"
DEBIAN_PROVIDES:append:rk3588 = "${@', rockchip-rga-abi (= 1.3.13)' if d.getVar('SRCREV') == '008bd5ef4fac29e3bfda2beff9ac4c4e3ef4125c' else ''}"
DEBIAN_BREAKS = "rk-camio-rga (<< 0.6.6)"
DEBIAN_CONFLICTS = "roboforge-extlinux, roboforge-board-boot"

SRC_URI = "file://50-board.conf.tmpl"
TEMPLATE_FILES = "50-board.conf.tmpl"
TEMPLATE_VARS += "DTB_FILES"

do_install() {
    install -Dm644 "${WORKDIR}/50-board.conf" "${D}/usr/share/u-boot-menu/conf.d/50-board.conf"
}
