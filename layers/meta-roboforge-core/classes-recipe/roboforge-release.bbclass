# SPDX-License-Identifier: GPL-3.0-or-later
OVERRIDES:append = ":pn-${PN}"
inherit dpkg-prebuilt

PV = "${RF_RELEASE_VERSION}"
DPKG_ARCH = "${RF_RELEASE_ARCH}"
HOMEPAGE = "https://github.com/${RF_RELEASE_REPO}"
SRC_URI = "${HOMEPAGE}/releases/download/v${PV}/${PN}_${PV}_${DPKG_ARCH}.deb"
SRC_URI[sha256sum] = "${RF_RELEASE_SHA256}"

python do_fetch() {
    local = bb.data.createCopy(d)
    local.setVar("BB_NO_NETWORK", "1")
    local.setVar("PREMIRRORS", "")
    local.setVar("MIRRORS", "")
    try:
        bb.fetch2.Fetch(d.getVar("SRC_URI").split(), local).download()
    except bb.fetch2.BBFetchException as exc:
        bb.fatal("%s; run ./build.sh prepare PRODUCT" % exc)
}
