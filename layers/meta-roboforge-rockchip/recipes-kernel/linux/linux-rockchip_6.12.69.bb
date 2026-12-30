# SPDX-License-Identifier: GPL-3.0-or-later
DESCRIPTION = "Rockchip ARM64 Linux kernel"
LICENSE = "GPL-2.0-only"
COMPATIBLE_MACHINE = "^(rk3588|rk3576)$"
inherit linux-kernel
PROVIDES += "virtual/kernel"

require rockchip-source.inc
SRC_URI:prepend = "${RF_LINUX_URI} "
S = "${WORKDIR}/git"
MAINTAINER = "RoboForge Build <build@roboforge.invalid>"
PR = "r9"
PR:rk3576 = "r11"
CHANGELOG_V = "${PV}+rf${PR}"
KERNEL_NAME_PROVIDED = "${KERNEL_NAME}"
LINUX_VERSION_EXTENSION = "-${RF_KERNEL_FLAVOUR}-${RF_KERNEL_PROFILE}"
# The machine metapackage selects the concrete provider for this release.
KERNEL_DEBIAN_DEPENDS:append = " linux-dtb-${KERNEL_NAME},"

# Noble linux-version enumerates vmlinuz-* on arm64. Isar hardcodes the
# destination separately from KERNEL_FILE. Keep its raw Image decompression.
do_prepare_build:append() {
    installer="${S}/debian/isar/install"
    sed -i 's|kimage_path="boot/vmlinux-|kimage_path="boot/${KERNEL_FILE}-|' "$installer"
    sed -i '/^    krel=.*kernelrelease)/a\    test "$krel" = "${KERNEL_NAME_PROVIDED}" || exit 1' "$installer"
}

SRC_URI:append:rknpu2 = " file://0001-rknpu-fix-6.12-dma-domain.patch \
            file://0005-rknpu-clean-queued-jobs-by-core-mask.patch"
# Both SoCs use the multi-RGA driver for DMA-BUF imports.
SRC_URI:append:rk3576 = " file://0008-rga3-account-imports-per-session.patch"
SRC_URI:append:rk3588 = " file://0003-inv-icm45600-backport.patch \
            file://0007-icm45686-single-fifo-scan.patch \
            file://0008-rga3-account-imports-per-session.patch"
SRC_URI += "file://rockchip-common.cfg file://${RF_SOC_FAMILY}.cfg file://containers.cfg file://${RF_KERNEL_PROFILE}.cfg"

# Shadow the vendor DTS Makefile in the disposable kernel source tree.
# Keep OF enabled and give dtbs_install an empty dtbs-list.
do_prepare_build:prepend() {
    printf '%s\n' '# DTBs are packaged separately.' > "${S}/arch/arm64/boot/dts/Kbuild"
}
