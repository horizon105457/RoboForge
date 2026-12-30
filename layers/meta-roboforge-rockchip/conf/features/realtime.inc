# SPDX-License-Identifier: GPL-3.0-or-later
RF_BOOT_EXTRA:append = " ${RF_RT_BOOT}"
IMAGE_INSTALL:append = " ${RF_RT_PACKAGE}"

python () {
    if not d.getVar("RF_RT_PACKAGE") or not d.getVar("RF_RT_BOOT"):
        bb.fatal("CPU isolation requires a platform policy")
}
