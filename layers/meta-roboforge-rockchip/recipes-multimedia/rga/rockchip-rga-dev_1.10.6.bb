# SPDX-License-Identifier: GPL-3.0-or-later
DESCRIPTION = "Rockchip RGA headers and pkg-config metadata"
require librga.inc
DEPENDS = "rockchip-rga-runtime"
DEBIAN_DEPENDS = "rockchip-rga-runtime (= ${CHANGELOG_V})"

do_install() {
    install -d "${D}/usr/include/rga" "${D}/usr/lib/aarch64-linux-gnu/pkgconfig"
    install -m 0644 "${S}"/include/*.h "${S}"/include/*.hpp "${D}/usr/include/rga/"
    cat > "${D}/usr/lib/aarch64-linux-gnu/pkgconfig/librga.pc" <<'EOF'
Name: librga
Description: Rockchip RGA im2d
Version: ${PV}
Libs: -L/usr/lib/aarch64-linux-gnu -lrga
Cflags: -I/usr/include/rga
EOF
}
