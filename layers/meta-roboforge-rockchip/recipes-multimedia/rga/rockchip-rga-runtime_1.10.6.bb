# SPDX-License-Identifier: GPL-3.0-or-later
DESCRIPTION = "Rockchip RGA im2d runtime for ARM64"
require librga.inc
DEBIAN_BUILD_DEPENDS = "libdrm-dev"
DEBIAN_DEPENDS = "\${shlibs:Depends}, \${misc:Depends}, libc6, libstdc++6, libgcc-s1"

do_install() {
    install -Dm644 "${S}/libs/Linux/gcc-aarch64/librga.so" "${D}/usr/lib/aarch64-linux-gnu/librga.so"
}

# Preserve the vendor binary and expose its unversioned SONAME to dpkg-shlibdeps.
do_prepare_build:append() {
    cat >> "${S}/debian/rules" <<'EOF'

override_dh_strip:
	:
override_dh_dwz:
	:
override_dh_makeshlibs:
	dh_makeshlibs
	dpkg-gensymbols -prockchip-rga-runtime -Pdebian/rockchip-rga-runtime -edebian/rockchip-rga-runtime/usr/lib/aarch64-linux-gnu/librga.so
EOF
}
