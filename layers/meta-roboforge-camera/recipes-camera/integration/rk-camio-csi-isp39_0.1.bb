# SPDX-License-Identifier: GPL-3.0-or-later
DESCRIPTION = "CamIO RK3576 CSI source and ISP39 platform plugin"
COMPATIBLE_MACHINE = "^rk3576$"
require camio.inc
python () {
    if d.getVar("RF_ISP") != "isp39":
        raise bb.parse.SkipRecipe("CamIO ISP39 requires a matching ISP provider")
}
S = "${WORKDIR}/source/rockchip/isp39"
DEPENDS = "rk-camio rockchip-rkaiq-isp39-headers rockchip-rkaiq-isp39-runtime"
PROVIDES += "rk-camio-full"

do_prepare_build() {
    cd "${S}"
    sh prepare.sh
}
