# SPDX-License-Identifier: GPL-3.0-or-later
DESCRIPTION = "RK3588 DDR and BL31 build inputs for U-Boot"
LICENSE = "CLOSED"
COMPATIBLE_MACHINE = "^rk3588$"
inherit dpkg-raw

RF_RKBIN_URI ?= "git://github.com/radxa/rkbin.git;protocol=https;branch=master"
SRC_URI = "${RF_RKBIN_URI}"
SRCREV = "cd2b28dc2c83dccdd99266bb2c43ea525bbf6c18"
S = "${WORKDIR}/git"
MAINTAINER = "RoboForge Build <build@roboforge.invalid>"
PR = "r1"
CHANGELOG_V = "${PV}+rf${PR}"

do_install() {
    cd "${S}/bin/rk35"
    ddr=rk3588_ddr_lp4_2112MHz_lp5_2736MHz_v1.08.bin
    bl31=rk3588_bl31_v1.34.elf
    sha256sum -c - <<EOF
138a2502bcea0cebe581833790060b21d39a67b603d8e7633d8505bd39adea7b  $ddr
cebf80ea8f701dc4c8b3c9771383e156eed8b62f2fb764c5217700c223e995a0  $bl31
EOF
    install -Dm644 "$ddr" "${D}/usr/lib/rkbin/rk3588/ddr.bin"
    install -Dm644 "$bl31" "${D}/usr/lib/rkbin/rk3588/bl31.elf"
    install -Dm644 "${S}/LICENSE.TXT" "${D}/usr/share/doc/${PN}/LICENSE.TXT"
}
