# SPDX-License-Identifier: GPL-3.0-or-later
# Both DRM drivers use Mesa. Only Panthor needs the CSF firmware.
IMAGE_INSTALL:append:panthor = " rockchip-gpu-firmware"
IMAGE_PREINSTALL:append = " libgl1-mesa-dri libegl-mesa0 libgbm1"
RF_DEVICE_GROUPS:append = " render"

python () {
    if d.getVar("RF_GPU_DRIVER") not in ("panthor", "panfrost"):
        bb.fatal("Unsupported GPU driver for this machine")
}
