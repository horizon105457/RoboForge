# SPDX-License-Identifier: GPL-3.0-or-later
DESCRIPTION = "CamIO UnixFD extension for GStreamer 1.24.2"
require camio.inc
S = "${WORKDIR}/source/unixfd"
LICENSE = "LGPL-2.1-or-later"
GST_ARCHIVE = "gst-plugins-bad1.0_1.24.2.orig.tar.xz"
SRC_URI += "https://archive.ubuntu.com/ubuntu/pool/universe/g/gst-plugins-bad1.0/${GST_ARCHIVE};unpack=0;name=gst"
SRC_URI[gst.sha256sum] = "448e32787bc82b586c6cb2f81c9a8ef404fea4f77f25566fe06e597a3f59136b"

do_prepare_build() {
    cd "${S}"
    sh prepare.sh "${WORKDIR}/${GST_ARCHIVE}"
}
