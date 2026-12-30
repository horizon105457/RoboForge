# SPDX-License-Identifier: GPL-3.0-or-later
DESCRIPTION = "RK3576 generic DDR and BL31 compile inputs"
LICENSE = "CLOSED"
COMPATIBLE_MACHINE = "^rk3576-soc$"
inherit dpkg-raw

SRC_URI = "git://github.com/rockchip-linux/rkbin.git;protocol=https;branch=master"
SRCREV = "${RF_RKBIN_REV}"
S = "${WORKDIR}/git"
MAINTAINER = "RoboForge Build <build@roboforge.invalid>"
PR = "r1"
CHANGELOG_V = "${PV}+rf${PR}"

do_install() {
    cd "${S}/bin/rk35"
    ddr=rk3576_ddr_lp4_2112MHz_lp5_2736MHz_v1.13.bin
    bl31=rk3576_bl31_v1.25.elf
    # Blob IDs from the pinned upstream tree. Do not substitute a board DDR.
    test "$(git hash-object "$ddr")" = 34d6981c68fb3faa148a9acfbd1195c230e52802
    test "$(git hash-object "$bl31")" = 5597abe15214a55a93097ec78b737ccdd9ff3f54
    dest="${D}/usr/lib/rkbin/rk3576"
    install -Dm644 "$ddr" "$dest/ddr.bin"
    install -Dm644 "$bl31" "$dest/bl31.elf"
    install -Dm644 "${S}/LICENSE" "${D}/usr/share/doc/${PN}/LICENSE"
    (cd "$dest" && sha256sum ddr.bin bl31.elf > SHA256SUMS)
}
