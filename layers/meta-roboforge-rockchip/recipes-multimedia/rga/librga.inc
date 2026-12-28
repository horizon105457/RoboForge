# SPDX-License-Identifier: GPL-3.0-or-later
LICENSE = "Apache-2.0"
inherit dpkg-raw
require recipes-multimedia/rockchip-media.inc
MEDIA_PROJECT = "librga"
MEDIA_ORIGIN = "https://github.com/airockchip/librga"
MEDIA_REV = "2b32edcb97b601b25683e2941d888c8515da6d55"
SRC_URI[source.sha256sum] = "614280517e8c06bac350234f6fe3ec68a15ab1394dc964202ddeae955aef1cbd"
DPKG_ARCH = "${DISTRO_ARCH}"
DEBIAN_COMPAT = "13"

do_install:append() {
    doc="${D}/usr/share/doc/${PN}"
    install -Dm644 "${S}/COPYING" "$doc/copyright"
    printf '%s\n%s\n' "${MEDIA_ORIGIN}" "${MEDIA_REV}" > "$doc/SOURCE.roboforge"
}
