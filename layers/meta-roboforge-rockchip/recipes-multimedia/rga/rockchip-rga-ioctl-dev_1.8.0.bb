# SPDX-License-Identifier: GPL-3.0-or-later
DESCRIPTION = "Rockchip public ioctl declaration for the tested RGA3 ABI"
LICENSE = "Apache-2.0"
inherit dpkg-raw
MAINTAINER = "RoboForge Build <build@roboforge.invalid>"
CHANGELOG_V = "${PV}+rfr1"
DEBIAN_COMPAT = "13"
RGA_ORIGIN = "https://raw.githubusercontent.com/airockchip/librga/3f9fd5176be9e1e8d9aec9e1202a0168ff205175"
SRC_URI = "${RGA_ORIGIN}/include/rga.h;name=header;downloadfilename=rga-1.8.0.h ${RGA_ORIGIN}/COPYING;name=license;downloadfilename=rga-1.8.0.COPYING"
SRC_URI[header.sha256sum] = "fe67652bd7c66d8308cbcc8180980316406ac4c3ca21f0757329509739290b10"
SRC_URI[license.sha256sum] = "58f1fdcee3211f839f749c1ed97ca87fd56d9d01d729bb74241eca9e2ac710bc"
do_install() {
    install -Dm644 "${WORKDIR}/rga-1.8.0.h" "${D}/usr/include/rockchip-ioctl/rga.h"
    install -Dm644 "${WORKDIR}/rga-1.8.0.COPYING" "${D}/usr/share/doc/${PN}/copyright"
}
