# SPDX-License-Identifier: GPL-3.0-or-later
DESCRIPTION = "CamIO RK3588 CSI source and ISP30 platform plugin"
COMPATIBLE_MACHINE = "^rk3588$"
require camio.inc
S = "${WORKDIR}/source/rockchip"
DEPENDS = "rk-camio rockchip-rkaiq-isp30-headers rockchip-rkaiq-runtime"
PROVIDES += "rk-camio-full"
