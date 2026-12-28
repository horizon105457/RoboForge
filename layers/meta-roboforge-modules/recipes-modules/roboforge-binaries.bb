# SPDX-License-Identifier: GPL-3.0-or-later
BBCLASSEXTEND = "${@' '.join('roboforge-binary:' + name for name in (d.getVar('RF_BINARY_MODULES') or '').split())}"

python () {
    if not d.getVar("BBEXTENDVARIANT"):
        raise bb.parse.SkipRecipe("Binary application template")
    if not d.getVar("RF_RELEASE_SHA256"):
        bb.fatal("Register and lock the release before selecting " + d.getVar("PN"))
}
