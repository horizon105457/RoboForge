# SPDX-License-Identifier: GPL-3.0-or-later
# Native build tools, target ament libraries. No access to the development tree.
DEPENDS += "${RF_ROS2_RECIPES}"
DEBIAN_COMPAT = "13"
MAINTAINER = "RoboForge Build <build@roboforge.invalid>"
DEBIAN_BUILD_DEPENDS = "cmake, python3-colcon-common-extensions:native, python3-catkin-pkg-modules:native, python3-empy, python3-yaml:native"
DEBIAN_DEPENDS = "\${shlibs:Depends}, \${misc:Depends}"
DESCRIPTION = "ROS 2 Jazzy application ${PN}"
FILESEXTRAPATHS:prepend := "${RF_MODULE_LAYER}/recipes-modules/files:"
SRC_URI += "file://colcon.mk"

do_prepare_build() {
    cd "${S}"
    test -z "$(git ls-tree --name-only HEAD -- debian)" || bbfatal "Use the regular source adapter for root debian/"
    epoch=$(git show -s --format=%ct HEAD)
    rev=$(git rev-parse HEAD)
    test "$rev" = "${RF_GIT_REV}" || bbfatal "Git revision mismatch"
    deb_debianize
    if [ -d deploy/debian ]; then
        cp -a deploy/debian/. debian/
        grep -Fxq 'Package: ${PN}' debian/control || bbfatal "Deployment package name mismatch"
    else
        printf '\noverride_dh_auto_install:\n\tcp -a image/. debian/${PN}/\n' >> debian/rules
        printf '\noverride_dh_shlibdeps:\n\tdh_shlibdeps -l/opt/ros/jazzy/lib\n' >> debian/rules
    fi
    if [ -f deploy/debian/control ]; then
        sed -i 's/^Build-Depends: /Build-Depends: ${DEBIAN_BUILD_DEPENDS}, /' debian/control
    fi
    for dep in ${RF_ROS2_BUILD_DEPENDS}; do
        case "$dep" in ros-jazzy-*) continue ;; esac
        sed -i "s/^Build-Depends: /Build-Depends: $dep, /" debian/control
    done
    for dep in ${RF_ROS2_DEPENDS}; do
        sed -i "s/^Depends: /Depends: $dep, /" debian/control
    done
    version="0~git$(date -u -d "@$epoch" +%Y%m%d.%H%M%S).g$(echo "$rev" | cut -c1-12)"
    maint=$(sed -n 's/^Maintainer: //p' debian/control)
    printf '%s (%s) noble; urgency=medium\n\n  * Build from %s.\n\n -- %s  %s\n' \
        "${PN}" "$version" "$rev" "$maint" "$(LC_ALL=C date -Ru -d "@$epoch")" > debian/changelog
    install -m644 "${WORKDIR}/colcon.mk" debian/colcon.mk
    printf '\ninclude debian/colcon.mk\n' >> debian/rules
}
