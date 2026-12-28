# SPDX-License-Identifier: GPL-3.0-or-later
RF_KERNEL_BRANCH = "develop-6.12-rkrobot-core"
RF_KERNEL_UPSTREAM = "git://github.com/horizon105457/kernel.git;protocol=https;branch=${RF_KERNEL_BRANCH}"
RF_LINUX_URI ?= "${RF_KERNEL_UPSTREAM}"
SRCREV = "008bd5ef4fac29e3bfda2beff9ac4c4e3ef4125c"

# Keep site mirrors and unrelated recipes on their native Git command.
python () {
    if d.getVar("RF_LINUX_URI") == d.getVar("RF_KERNEL_UPSTREAM"):
        d.setVar("FETCHCMD_git", "python3 -B /work/scripts/kernel_git.py ${RF_KERNEL_BRANCH} ${SRCREV}")
}

# Refuse to label a different upstream series as compatible.
python () {
    if not d.getVar("PV").startswith(d.getVar("RF_KERNEL_SERIES") + "."):
        raise bb.parse.SkipRecipe("Select the matching Rockchip kernel series")
    if d.getVar("PV") != d.getVar("RF_KERNEL_VERSION"):
        raise bb.parse.SkipRecipe("Select the pinned kernel release")
}
