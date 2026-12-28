# SPDX-License-Identifier: GPL-3.0-or-later
DEBIAN_DEPENDS = "libc6, libstdc++6, libgcc-s1"
do_prepare_build:append() {
    cat >> "${S}/debian/rules" <<'RULES'

override_dh_strip:
	:
override_dh_dwz:
	:
override_dh_makeshlibs:
	dh_makeshlibs
	dpkg-gensymbols -p${PN} -Pdebian/${PN} -edebian/${PN}/usr/${NPU_DESTINATION}
RULES
}
