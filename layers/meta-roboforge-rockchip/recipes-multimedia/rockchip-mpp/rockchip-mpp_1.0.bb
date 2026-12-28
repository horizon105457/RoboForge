# SPDX-License-Identifier: GPL-3.0-or-later
DESCRIPTION = "Rockchip Media Process Platform"
LICENSE = "Apache-2.0 & MIT"
inherit dpkg
require recipes-multimedia/rockchip-media.inc
MEDIA_PROJECT = "mpp"
MEDIA_ORIGIN = "https://github.com/rockchip-linux/mpp"
MEDIA_REV = "0986d01294d5c2449c14cf13af9b740368c33967"
PV = "1.0+git${@d.getVar('MEDIA_REV')[:12]}"
SRC_URI[source.sha256sum] = "11f54ea01ac40d9ec309f0e465688ba7cc5b5f9b438fcd0ce761c632d0b68089"
SRC_URI += "file://rules file://0001-sdk-package-source.patch"
PROVIDES += "librockchip-mpp1"

do_prepare_build() {
    media_prepare_debian
}
