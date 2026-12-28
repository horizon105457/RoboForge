# SPDX-License-Identifier: GPL-3.0-or-later
DESCRIPTION = "DroneCAN v0 static library, SocketCAN adapter and DSDL definitions"
HOMEPAGE = "https://github.com/DroneCAN/libcanard"
LICENSE = "MIT"
inherit dpkg
MAINTAINER = "RoboForge Build <build@roboforge.invalid>"
DEBIAN_COMPAT = "13"
DPKG_ARCH = "${DISTRO_ARCH}"
CHANGELOG_V = "${PV}+rfr1"
CANARD_REV = "601ed35467e0ac38819df17cd7c918de19f62d58"
DSDL_REV = "b4653c7abc3c47cb31b16efa24ea755232774756"
SRC_URI = "https://codeload.github.com/DroneCAN/libcanard/tar.gz/${CANARD_REV};downloadfilename=libcanard-${CANARD_REV}.tar.gz;name=lib \
           https://codeload.github.com/DroneCAN/DSDL/tar.gz/${DSDL_REV};downloadfilename=DSDL-${DSDL_REV}.tar.gz;name=dsdl \
           file://rules"
SRC_URI[lib.sha256sum] = "d485a635e257182a5d34ecc1858a823c9b391a78a22760d80abb973fc60ff304"
SRC_URI[dsdl.sha256sum] = "1dab631fa41f1e7f7adce1f7edbf31bf11c4346886aeebaf9b89d0528e43cb00"

do_prepare_build() {
    lib="${WORKDIR}/libcanard-${CANARD_REV}"
    dsdl="${WORKDIR}/DSDL-${DSDL_REV}"
    install -d "${S}/libcanard/canard" "${S}/libcanard/drivers/socketcan" "${S}/DSDL"
    install -m644 "$lib"/canard*.h "$lib/canard.c" "$lib/LICENSE" "${S}/libcanard/"
    install -m644 "$lib"/canard/*.h "${S}/libcanard/canard/"
    install -m644 "$lib"/drivers/socketcan/socketcan.[ch] "${S}/libcanard/drivers/socketcan/"
    cp -r "$dsdl/uavcan" "$dsdl/LICENSE" "${S}/DSDL/"
    deb_debianize
    cat "$lib/LICENSE" "$dsdl/LICENSE" > "${S}/debian/copyright"
}
