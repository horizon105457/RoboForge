# SPDX-License-Identifier: GPL-3.0-or-later
# This provider is supplied by the Rockchip layer. SoC metadata names
# concrete runtime packages and a bridge only for supported combinations.
DISTRO_APT_SOURCES:arm64 = "conf/distro/noble-universe-arm64.list"
IMAGE_INSTALL:append = "${@' ' + d.getVar('RF_MEDIA_CODEC') if d.getVar('RF_FEATURE_MULTIMEDIA_CODEC') == '1' else ''}"
IMAGE_INSTALL:append = "${@' ' + d.getVar('RF_MEDIA_PROCESSING') if d.getVar('RF_FEATURE_MULTIMEDIA_PROCESSING') == '1' else ''}"
RF_GSTREAMER_BRIDGE = "${@d.getVar('RF_MEDIA_GST') if d.getVar('RF_FEATURE_MULTIMEDIA_CODEC') == d.getVar('RF_FEATURE_MULTIMEDIA_PROCESSING') == '1' else ''}"
RF_DEVICE_GROUPS:append = " video render"
IMAGE_INSTALL:append = "${@' ' + d.getVar('RF_MEDIA_PROCESSING_DEV') if d.getVar('RF_FEATURE_MULTIMEDIA_DEVELOPMENT') == d.getVar('RF_FEATURE_MULTIMEDIA_PROCESSING') == '1' else ''}"
