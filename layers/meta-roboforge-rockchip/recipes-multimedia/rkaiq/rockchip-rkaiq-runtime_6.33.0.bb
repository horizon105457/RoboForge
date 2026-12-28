# SPDX-License-Identifier: GPL-3.0-or-later
DESCRIPTION = "RK3588 ISP30 RKAIQ shared library"
require rkaiq.inc
PR = "r2"
DEBIAN_BUILD_DEPENDS = "chrpath"
DEBIAN_DEPENDS = "\${shlibs:Depends}, \${misc:Depends}, libc6, libstdc++6, libgcc-s1, libdrm2"

do_install() {
    install -d "${D}/usr/lib/aarch64-linux-gnu"
    dpkg-deb --fsys-tarfile "${RKAIQ_INPUT}" | tar -xO ./usr/lib/librkaiq.so \
        > "${D}/usr/lib/aarch64-linux-gnu/librkaiq.so"
}

do_prepare_build:append() {
    cat >> ${S}/debian/rules <<'EOF'

# Drop the vendor build directories and empty path component from DT_RPATH.
execute_after_dh_install:
	chrpath -d debian/rockchip-rkaiq-runtime/usr/lib/aarch64-linux-gnu/librkaiq.so

override_dh_strip:
	:
override_dh_dwz:
	:
EOF
}
