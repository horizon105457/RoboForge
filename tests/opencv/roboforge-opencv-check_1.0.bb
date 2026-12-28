# SPDX-License-Identifier: GPL-3.0-or-later
DESCRIPTION = "Test the target OpenCV development packages in an isolated sbuild"
LICENSE = "GPL-3.0-or-later"
inherit dpkg
MAINTAINER = "RoboForge Build <build@roboforge.invalid>"
# Test target package discovery and execute CTest on the target architecture.
ISAR_CROSS_COMPILE = "0"
DEBIAN_COMPAT = "13"
DEBIAN_BUILD_DEPENDS = "cmake, pkg-config, libopencv-dev"
DEBIAN_DEPENDS = "\${shlibs:Depends}, \${misc:Depends}"
FILESEXTRAPATHS:prepend := "${THISDIR}:"
SRC_URI = "file://CMakeLists.txt file://main.c file://vision.cpp"

do_prepare_build() {
    install -d "${S}"
    install -m 0644 "${WORKDIR}/CMakeLists.txt" "${WORKDIR}/main.c" "${WORKDIR}/vision.cpp" "${S}/"
    deb_debianize
}
