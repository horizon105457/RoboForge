# SPDX-License-Identifier: GPL-3.0-or-later
# Pinned vendor release for local use. Do not run package scripts.
LICENSE = "CLOSED"
RKAIQ_SOC ?= "rk3588"
COMPATIBLE_MACHINE = "^${RKAIQ_SOC}$"
inherit dpkg-raw
MAINTAINER = "RoboForge Build <build@roboforge.invalid>"
PR = "r1"
CHANGELOG_V = "${PV}+rf${PR}"
DPKG_ARCH = "${DISTRO_ARCH}"
RKAIQ_REV = "6469fce266584e13b8eaf37a496399d2040c6601"
RKAIQ_FILE ?= "rkaiq-${RKAIQ_REV}-arm64.deb"
RKAIQ_ORIGIN = "https://gitlab.com/rk3588_linux/linux/debian/-/raw/${RKAIQ_REV}/packages/arm64/rkaiq/camera_engine_rkaiq_${RKAIQ_SOC}_arm64.deb"
SRC_URI = "${RKAIQ_ORIGIN};downloadfilename=${RKAIQ_FILE};subdir=vendor;unpack=0;name=rkaiq"
RKAIQ_SHA256 ?= "1e104d4eb086997870d5f8db275b673660888ff0ab08b027ecf2d5e46d08b7e1"
SRC_URI[rkaiq.sha256sum] = "${RKAIQ_SHA256}"
RKAIQ_INPUT = "${WORKDIR}/vendor/${RKAIQ_FILE}"

do_install:append() {
    install -d "${D}/usr/share/doc/${PN}"
    printf '%s\n' "${RKAIQ_ORIGIN}" "Local use only. Redistribution not established." \
        > "${D}/usr/share/doc/${PN}/SOURCE.roboforge"
}
