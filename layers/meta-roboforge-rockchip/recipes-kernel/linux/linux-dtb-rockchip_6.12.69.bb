# SPDX-License-Identifier: GPL-3.0-or-later
DESCRIPTION = "Rockchip device tree for ${MACHINE} (${RF_BSP_VARIANT})"
LICENSE = "GPL-2.0-only"
COMPATIBLE_MACHINE = "^rk3588$"
inherit dpkg rockchip-board
require rockchip-source.inc

PN = "${RF_DTB_PACKAGE}"
PROVIDES += "linux-dtb-rockchip"
MAINTAINER = "RoboForge Build <build@roboforge.invalid>"
PR = "r7"
DEBIAN_PROVIDES = "linux-dtb-${KERNEL_NAME}"
CHANGELOG_V = "${PV}+rf${PR}"
DEBIAN_COMPAT = "13"
DEBIAN_BUILD_DEPENDS = "device-tree-compiler, gcc:native"

SRC_URI:prepend = "${RF_LINUX_URI};nocheckout=1;destsuffix=linux "
SRC_URI += "file://rules"
S = "${WORKDIR}/dt-source"

# Extract only the vendor includes and Kbuild tools from the pinned Git objects.
# No kernel checkout, .config, headers package or kernel build is required.
do_prepare_build[cleandirs] += "${S}"
do_prepare_build() {
    obj=arch/arm64/boot/dts/rockchip
    git -C "${WORKDIR}/linux" archive "${SRCREV}" \
        "$obj/*.dtsi" include/dt-bindings \
        scripts/dtc/include-prefixes/arm64 scripts/dtc/include-prefixes/dt-bindings \
        scripts/Kbuild.include scripts/Makefile.compiler scripts/Makefile.build \
        scripts/Makefile.lib scripts/Makefile.dtbs scripts/basic/fixdep.c scripts/include \
        | tar -x -C "${S}"

    deb_debianize
    dest="${RF_DTB_ROOT}/${DTB_FILES}"
    printf '%s %s\n' "$obj/${RF_BOARD_DTS}.dtb" "$(dirname "$dest")" > "${S}/debian/install"
    # Isar exports the /usr/lib copy. For split disks dpkg also owns the
    # firmware-visible copy, so upgrades and downgrades need no sync hook.
    printf '%s %s\n' "$obj/${RF_BOARD_DTS}.dtb" "$(dirname "/boot/dtb/${KERNEL_NAME}/${DTB_FILES}")" >> "${S}/debian/install"
    rockchip_install_dts "${S}/$obj"
}
