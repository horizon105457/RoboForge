# SPDX-License-Identifier: GPL-3.0-or-later
# The firmware follows the SoC. The graphical session is selected separately.
IMAGE_INSTALL:append:panthor = " rockchip-gpu-firmware"
IMAGE_PREINSTALL:append:panthor = " libgl1-mesa-dri libegl-mesa0 libgbm1"
RF_DEVICE_GROUPS:append:panthor = " render"

python () {
    if d.getVar("RF_GPU_STACK") != "panthor":
        bb.fatal("Unsupported GPU stack for this machine")
}
