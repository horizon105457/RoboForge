# SPDX-License-Identifier: GPL-3.0-or-later
DESCRIPTION = "Arm Mali G610 CSF firmware for Panthor"
LICENSE = "CLOSED"
COMPATIBLE_MACHINE = "^rk3588$"
inherit dpkg-raw
MAINTAINER = "RoboForge Build <build@roboforge.invalid>"
CHANGELOG_V = "${PV}+rfr1"
FW_COMMIT = "552ed9b8d523588116adf4193bb4a40813bc0fc7"
FW_ORIGIN = "https://gitlab.com/kernel-firmware/linux-firmware/-/raw/${FW_COMMIT}"
FW_PATH = "arm/mali/arch10.8/mali_csffw.bin"
SRC_URI = "${FW_ORIGIN}/${FW_PATH};name=firmware;unpack=0;downloadfilename=mali_csffw-${FW_COMMIT}.bin \
           ${FW_ORIGIN}/LICENCE.mali_csffw;name=notice;unpack=0;downloadfilename=LICENCE.mali_csffw-${FW_COMMIT}"
SRC_URI[firmware.sha256sum] = "43c3c36b914c031d88ae152fd89019d8f99ad41d9879fb5ab7496ed13f7b378b"
SRC_URI[notice.sha256sum] = "ebedc86d1767186a66dcb59ce8dcb97c5fd9ac10de2adaacad226714e4712f6d"

do_install() {
    install -Dm644 "${WORKDIR}/mali_csffw-${FW_COMMIT}.bin" "${D}/usr/lib/firmware/${FW_PATH}"
    install -Dm644 "${WORKDIR}/LICENCE.mali_csffw-${FW_COMMIT}" "${D}/usr/share/doc/${PN}/copyright"
}
