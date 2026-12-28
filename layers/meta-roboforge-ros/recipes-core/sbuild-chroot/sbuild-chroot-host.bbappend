# SPDX-License-Identifier: GPL-3.0-or-later
# Jazzy packages depend on non-Multi-Arch Python tools. Resolve their closure
# for the target, but expose only /opt/ros to native colcon and Python.
ROOTFS_INSTALL_COMMAND_BEFORE_EXPORT:append = "${@' rf_ros_underlay' if d.getVar('RF_ROS2_MODULES') else ''}"
rf_ros_underlay[network] = "${TASK_USE_NETWORK}"
rf_ros_underlay[weight] = "100"
rf_ros_underlay() {
    rootfs_cmd "${ROOTFSDIR}" -- /bin/sh -ec '
        cd /tmp
        apt-get -s -o APT::Architecture=${DISTRO_ARCH} -o Dir::State::status=/dev/null \
            -o Debug::NoLocking=1 --no-install-recommends install \
            ros-jazzy-ament-cmake ${RF_ROS2_UNDERLAY} > plan
        sed -n "s/^Inst \\(ros-jazzy-[a-z0-9-]*\\).*/\\1:${DISTRO_ARCH}/p" plan > packages
        test -s packages
        xargs apt-get -o Acquire::Retries=3 download < packages
        for pkg in *.deb; do dpkg-deb -x "$pkg" target; done
        cp -a target/opt/ros /opt/
        test -f /opt/ros/jazzy/setup.sh
    '
}
