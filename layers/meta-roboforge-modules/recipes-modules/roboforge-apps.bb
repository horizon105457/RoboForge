# SPDX-License-Identifier: GPL-3.0-or-later
# Each registered application gets its own PN, task signatures and workdir.
BBCLASSEXTEND = "${@' '.join('roboforge-app:' + name for name in (d.getVar('RF_GENERIC_MODULES') or '').split())}"

python () {
    if not d.getVar("BBEXTENDVARIANT"):
        raise bb.parse.SkipRecipe("Application template")
}
