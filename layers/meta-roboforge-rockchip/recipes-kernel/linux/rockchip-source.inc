# SPDX-License-Identifier: GPL-3.0-or-later
RF_LINUX_URI ?= "git://github.com/horizon105457/kernel.git;protocol=https;branch=develop-6.12-rkrobot-core"
SRCREV = "008bd5ef4fac29e3bfda2beff9ac4c4e3ef4125c"

# Refuse to label a different upstream series as compatible.
python () {
    if not d.getVar("PV").startswith(d.getVar("RF_KERNEL_SERIES") + "."):
        raise bb.parse.SkipRecipe("Select the matching Rockchip kernel series")
    if d.getVar("PV") != d.getVar("RF_KERNEL_VERSION"):
        raise bb.parse.SkipRecipe("Select the pinned kernel release")
}
