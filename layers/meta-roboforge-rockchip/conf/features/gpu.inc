# SPDX-License-Identifier: GPL-3.0-or-later
# The firmware follows the SoC. The graphical session is selected separately.
IMAGE_INSTALL:append:rk3588 = " rockchip-gpu-firmware"
IMAGE_PREINSTALL:append:rk3588 = " libgl1-mesa-dri libegl-mesa0 libgbm1"
RF_DEVICE_GROUPS:append:rk3588 = " render"
