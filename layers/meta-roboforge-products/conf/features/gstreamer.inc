# SPDX-License-Identifier: GPL-3.0-or-later
# Bridge only to infrastructure explicitly selected by the product.
RF_GSTREAMER_BRIDGE ??= ""
def rf_gst_bridge(d):
    mode = d.getVar("RF_FEATURE_GSTREAMER_HARDWARE")
    bridge = d.getVar("RF_GSTREAMER_BRIDGE")
    if mode == "1" and not bridge:
        bb.fatal("No GStreamer hardware bridge for the selected platform capabilities")
    return " " + bridge if bridge and mode != "0" else ""

IMAGE_INSTALL:append = "${@rf_gst_bridge(d)}"
DISTRO_APT_SOURCES:arm64 = "conf/distro/noble-universe-arm64.list"
IMAGE_PREINSTALL:append = " libgstreamer1.0-0 ${RF_FEATURE_GSTREAMER_PACKAGES}"
IMAGE_PREINSTALL:append = " ${@' '.join('gstreamer1.0-' + (p if p == 'libav' else 'plugins-' + p) for p in d.getVar('RF_FEATURE_GSTREAMER_PLUGINS').split())}"
IMAGE_PREINSTALL:append = "${@' gstreamer1.0-tools' if d.getVar('RF_FEATURE_GSTREAMER_TOOLS') == '1' else ''}"
IMAGE_PREINSTALL:append = "${@' python3-gst-1.0' if d.getVar('RF_FEATURE_GSTREAMER_PYTHON') == '1' else ''}"
IMAGE_PREINSTALL:append = "${@' libgstreamer1.0-dev libgstreamer-plugins-base1.0-dev' if d.getVar('RF_FEATURE_GSTREAMER_DEVELOPMENT') == '1' else ''}"
