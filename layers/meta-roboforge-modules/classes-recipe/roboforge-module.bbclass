# SPDX-License-Identifier: GPL-3.0-or-later
inherit dpkg
OVERRIDES:append = ":pn-${PN}"
unset GITPKGV
RF_MODULE ?= "${PN}"
RF_MODULE_FILE = "${@os.path.basename(d.getVar('FILE'))}"
RF_GIT_URI = "${RF_GIT_URI_${RF_MODULE}}"
RF_GIT_BRANCH = "${RF_GIT_BRANCH_${RF_MODULE}}"
RF_GIT_REV = "${RF_GIT_REV_${RF_MODULE}}"
RF_MANAGED_URI = "${RF_GIT_URI};branch=${RF_GIT_BRANCH};destsuffix=source;lfs=0"
SRC_URI = "${RF_MANAGED_URI}"
SRCREV = "${RF_GIT_REV}"
S = "${WORKDIR}/source"

python () {
    module = d.getVar("RF_MODULE")
    if not d.getVar("RF_GIT_REV_" + module):
        raise bb.parse.SkipRecipe("Inactive source module: " + module)
    if not d.getVar("BBEXTENDVARIANT") and module in (d.getVar("RF_GENERIC_MODULES") or "").split():
        raise bb.parse.SkipRecipe("Selected generic source provider")
}

python do_fetch() {
    managed = d.getVar("RF_MANAGED_URI")
    urls = d.getVar("SRC_URI").split()
    if urls.count(managed) != 1:
        bb.fatal("Expected exactly one managed Git input")
    urls.remove(managed)
    local = bb.data.createCopy(d)
    local.setVar("BB_NO_NETWORK", "1")
    local.setVar("PREMIRRORS", "")
    local.setVar("MIRRORS", "")
    try:
        fetcher = bb.fetch2.Fetch([managed], local)
        ud = fetcher.ud[managed]
        if ud.method.need_update(ud, local):
            raise bb.fetch2.FetchError("Incomplete local Git input", managed)
        fetcher.download()
    except bb.fetch2.BBFetchException as exc:
        bb.fatal("%s; run ./build.sh prepare PRODUCT" % exc)
    if urls:
        bb.fetch2.Fetch(urls, d).download()
}
