# SPDX-License-Identifier: GPL-3.0-or-later
DESCRIPTION = "RK3588 ISP30 development headers"
require rkaiq.inc
DEBIAN_DEPENDS = "libdrm-dev"

do_install() {
    dest="${D}/usr/include/rkrobot/camera/isp30"
    install -d "$dest"
    dpkg-deb --fsys-tarfile "${RKAIQ_INPUT}" | \
        tar -x -C "$dest" --strip-components=4 --wildcards './usr/include/rkaiq/*.h'
    test -f "$dest/uAPI2/rk_aiq_user_api2_sysctl.h"
}
