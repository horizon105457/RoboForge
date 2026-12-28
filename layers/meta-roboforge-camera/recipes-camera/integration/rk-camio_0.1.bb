# SPDX-License-Identifier: GPL-3.0-or-later
DESCRIPTION = "Local DMA-BUF frame publisher and optional RTSP preview"
require camio.inc
LICENSE:append = " & Apache-2.0"
DEPENDS = "gstreamer1.0-rkrobot-unixfd rockchip-rga-ioctl-dev"
PROVIDES += "rk-camio-preview rk-camio-rga librkrobot-camera-api3 rkrobot-camera-dev rkrobot-scam-source"
