# SPDX-License-Identifier: GPL-3.0-or-later
COMPATIBLE_MACHINE = "^(rk3588|rk3576)$"
MAINTAINER = "RoboForge Build <build@roboforge.invalid>"
PR = "r1"
CHANGELOG_V = "${PV}+rf${PR}"
SRC_URI = "${MEDIA_ORIGIN}/archive/${MEDIA_REV}.tar.gz;downloadfilename=${MEDIA_PROJECT}-${MEDIA_REV}.tar.gz;name=source"
S = "${WORKDIR}/${MEDIA_PROJECT}-${MEDIA_REV}"

# Retain upstream binary package names, splits and copyright files.
media_prepare_debian() {
    install -m 0755 "${WORKDIR}/rules" "${S}/debian/rules"
    install -d "${S}/debian/source"
    printf '%s\n' '3.0 (native)' > "${S}/debian/source/format"
    printf '%s\n%s\n' "${MEDIA_ORIGIN}" "${MEDIA_REV}" > "${S}/SOURCE.roboforge"
    echo SOURCE.roboforge >> "${S}/debian/docs"
    deb_add_changelog
}
