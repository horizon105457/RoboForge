# SPDX-License-Identifier: GPL-3.0-or-later
# Machines and BSP layers compose the inputs for the selected DTB.
SRC_URI += "${RF_DTS_SRC}"

rockchip_install_dts() {
    (cd "${WORKDIR}" && install -m 0644 ${RF_DTS_FILES} "$1/")
    install -m 0644 "${WORKDIR}/${RF_DTS_COPYRIGHT}" "${S}/debian/copyright"
}
