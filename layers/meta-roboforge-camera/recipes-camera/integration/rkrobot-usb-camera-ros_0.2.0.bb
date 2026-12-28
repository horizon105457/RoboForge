# SPDX-License-Identifier: GPL-3.0-or-later
DESCRIPTION = "ROS 2 Jazzy SCAM stereo driver and interfaces"
COMPATIBLE_MACHINE = "^rk3588$"
RF_MODULE = "scam-ros2"
require camera.inc
ISAR_CROSS_COMPILE = "0"
DEPENDS = "rk-camio gstreamer-rockchip"
PROVIDES += "rkrobot-usb-camera-interfaces"
