# SPDX-License-Identifier: GPL-3.0-or-later
# Keep rootless GnuPG socket paths short and separate host from target.
BOOTSTRAP_TMPDIR = "${TOPDIR}/tmp/${PN}"
do_generate_keyrings[dirs] = "${BOOTSTRAP_TMPDIR} ${DEBDIR}"
