# SPDX-License-Identifier: GPL-3.0-or-later
DESCRIPTION = "GStreamer Rockchip MPP codec plugin with RGA support"
LICENSE = "LGPL-2.1-or-later"
inherit dpkg
require recipes-multimedia/rockchip-media.inc
MEDIA_PROJECT = "mirrors"
MEDIA_ORIGIN = "https://github.com/JeffyCN/mirrors"
MEDIA_REV = "a0d45af504099b4b82f3d3377019a63d357e7cef"
PV = "1.14.4+git${@d.getVar('MEDIA_REV')[:12]}"
SRC_URI[source.sha256sum] = "c319e2fb2f54868e222a46a770218c7f2833ead34067fc059a83535304342d48"
SRC_URI += "file://rules file://0001-sdk-package-dependencies.patch"
DEPENDS = "rockchip-mpp rockchip-rga-dev"
PROVIDES += "gstreamer1.0-rockchip1"

do_prepare_build() {
    media_prepare_debian
}
