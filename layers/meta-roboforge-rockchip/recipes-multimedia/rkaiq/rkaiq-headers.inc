# SPDX-License-Identifier: GPL-3.0-or-later
require rkaiq.inc
DEBIAN_DEPENDS = "libdrm-dev"

do_install() {
    dest="${D}/usr/include/rkrobot/camera/${RF_ISP}"
    install -d "$dest"
    dpkg-deb --fsys-tarfile "${RKAIQ_INPUT}" | \
        tar -x -C "$dest" --strip-components=4 --wildcards './usr/include/rkaiq/*.h'
    test -f "$dest/uAPI2/rk_aiq_user_api2_sysctl.h"
}
