# SPDX-License-Identifier: GPL-3.0-or-later
DESCRIPTION = "CM5 isolated CPU defaults for systemd"
LICENSE = "GPL-3.0-or-later"
COMPATIBLE_MACHINE = "^orangepi-cm5$"
inherit dpkg-raw

MAINTAINER = "RoboForge Build <build@roboforge.invalid>"
DEBIAN_COMPAT = "13"
DEBIAN_DEPENDS = "systemd"
SRC_URI = "file://manager.conf file://housekeeping.conf file://roboforgert.slice file://cpu.conf"

do_install() {
    # Debian conffiles. Use the same policy for the three ordinary slices.
    base="${D}/etc/systemd"
    install -Dm644 "${WORKDIR}/manager.conf" "$base/system.conf.d/60-roboforge.conf"
    for name in system user machine; do
        install -Dm644 "${WORKDIR}/housekeeping.conf" "$base/system/$name.slice.d/60-roboforge.conf"
    done
    install -Dm644 "${WORKDIR}/roboforgert.slice" "$base/system/roboforgert.slice"
    install -Dm644 "${WORKDIR}/cpu.conf" "${D}/etc/tmpfiles.d/60-roboforge-cpu.conf"
}
