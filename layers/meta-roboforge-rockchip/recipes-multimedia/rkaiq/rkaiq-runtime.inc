# SPDX-License-Identifier: GPL-3.0-or-later
require rkaiq.inc
RKAIQ_LIBDIR ?= "/usr/lib/aarch64-linux-gnu"
PR = "r2"
DEBIAN_BUILD_DEPENDS = "chrpath"
DEBIAN_DEPENDS = "\${shlibs:Depends}, \${misc:Depends}, libc6, libstdc++6, libgcc-s1, libdrm2"

do_install() {
    install -d "${D}${RKAIQ_LIBDIR}"
    dpkg-deb --fsys-tarfile "${RKAIQ_INPUT}" | tar -xO ./usr/lib/librkaiq.so \
        > "${D}${RKAIQ_LIBDIR}/librkaiq.so"
}

do_prepare_build:append() {
    cat >> ${S}/debian/rules <<'EOF'

# Drop the vendor build directories and empty path component from DT_RPATH.
execute_after_dh_install:
	chrpath -d debian/${PN}${RKAIQ_LIBDIR}/librkaiq.so

override_dh_strip:
	:
override_dh_dwz:
	:
EOF
}
