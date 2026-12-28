# SPDX-License-Identifier: GPL-3.0-or-later
DESCRIPTION = "Rockchip NPU device permissions and diagnostics"
LICENSE = "GPL-3.0-or-later"
COMPATIBLE_MACHINE = "^rk3588$"
inherit dpkg-raw

MAINTAINER = "RoboForge Build <build@roboforge.invalid>"
CHANGELOG_V = "${PV}+rfr3"
DEBIAN_COMPAT = "13"
DEBIAN_DEPENDS = "adduser, udev, python3"
SRC_URI = "file://99-rkrobot-npu.rules file://postinst file://rkrobot-npu-info file://copyright"

do_install() {
    install -Dm644 "${WORKDIR}/copyright" "${D}/usr/share/doc/${PN}/copyright"
    install -Dm644 "${WORKDIR}/99-rkrobot-npu.rules" "${D}/usr/lib/udev/rules.d/99-rkrobot-npu.rules"
    install -Dm755 "${WORKDIR}/rkrobot-npu-info" "${D}/usr/bin/rkrobot-npu-info"
}
