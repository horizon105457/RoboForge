# SPDX-License-Identifier: GPL-3.0-or-later
LICENSE = "CLOSED"
inherit dpkg-raw

RF_RKBIN_URI ?= "git://github.com/rockchip-linux/rkbin.git;protocol=https;branch=master"
SRC_URI = "${RF_RKBIN_URI}"
SRCREV = "${RF_RKBIN_REV}"
S = "${WORKDIR}/git"
MAINTAINER = "RoboForge Build <build@roboforge.invalid>"
PR = "r2"
CHANGELOG_V = "${PV}+rf${PR}"

do_install() {
    dest="${D}/usr/lib/rkbin/${RF_SOC_FAMILY}"
    install -d "$dest"
    cd "$dest"
    git -C "${S}" show "${RF_RKBIN_DDR_REV}:bin/rk35/${RK_DDR}" > ddr.bin
    git -C "${S}" show "${RF_RKBIN_BL31_REV}:bin/rk35/${RK_BL31}" > bl31.elf
    printf '%s  %s\n' "${RK_DDR_SHA256}" ddr.bin "${RK_BL31_SHA256}" bl31.elf > SHA256SUMS
    sha256sum -c SHA256SUMS
    install -Dm644 "${S}/LICENSE" "${D}/usr/share/doc/${PN}/LICENSE"
}
