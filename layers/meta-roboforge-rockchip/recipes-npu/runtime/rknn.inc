# SPDX-License-Identifier: GPL-3.0-or-later
require vendor.inc
SRCREV = "2c723177a94fac65cbc036d722907ddbc91980cf"
SRC_URI = "git://github.com/airockchip/rknn-toolkit2.git;protocol=https;branch=master;destsuffix=vendor;lfs=0"
NPU_ORIGIN = "https://github.com/airockchip/rknn-toolkit2/blob/${SRCREV}"
NPU_FILE = "${NPU_ASSET}"
NPU_NOTICE = "LICENSE"
SRC_URI[notice.sha256sum] = "d005b4a9a787ac1023fc7d353d9f263047e892b4edb9207303915e4a29b93c8e"

# Git pins the tree. Also verify the exact vendor payload recorded in the deb.
python do_unpack:append() {
    import hashlib
    from pathlib import Path
    vendor = Path(d.getVar("WORKDIR")) / "vendor"
    for name, key in (("asset", "NPU_FILE"), ("notice", "NPU_NOTICE")):
        path = vendor / d.getVar(key)
        if hashlib.sha256(path.read_bytes()).hexdigest() != d.getVarFlag("SRC_URI", name + ".sha256sum"):
            bb.fatal("Unexpected RKNN file: %s" % path)
}
