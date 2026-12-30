# SPDX-License-Identifier: GPL-3.0-or-later
# Local use only. Preserve each upstream notice and the exact vendor payload.
LICENSE = "CLOSED"
COMPATIBLE_MACHINE = "^rknpu2$"
inherit dpkg-raw
DPKG_ARCH = "${DISTRO_ARCH}"
PR = "r2"
CHANGELOG_V = "${PV}+rf${PR}"
MAINTAINER = "RoboForge Build <build@roboforge.invalid>"
SRC_URI = "${NPU_ORIGIN}/${NPU_ASSET};downloadfilename=${NPU_FILE};subdir=vendor;unpack=0;name=asset \
           ${NPU_ORIGIN}/LICENSE;downloadfilename=${NPU_NOTICE};subdir=vendor;unpack=0;name=notice"
do_install() {
    install -Dm644 "${WORKDIR}/vendor/${NPU_FILE}" "${D}/usr/${NPU_DESTINATION}"
    install -Dm644 "${WORKDIR}/vendor/${NPU_NOTICE}" "${D}/usr/share/doc/${PN}/copyright"
    # Record the upstream inputs, independent of any local download mirror.
    printf '%s  %s\n' \
        "${@d.getVarFlag('SRC_URI', 'asset.sha256sum')}" "${NPU_ORIGIN}/${NPU_ASSET}" \
        "${@d.getVarFlag('SRC_URI', 'notice.sha256sum')}" "${NPU_ORIGIN}/LICENSE" \
        > "${D}/usr/share/doc/${PN}/SOURCE.roboforge"
}
