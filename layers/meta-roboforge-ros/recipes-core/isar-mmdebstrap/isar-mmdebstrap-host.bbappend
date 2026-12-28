# SPDX-License-Identifier: GPL-3.0-or-later
# Cross sbuild requires an authenticated target ROS index in the host bootstrap.
HOST_DISTRO_APT_SOURCES:append = "${@' conf/distro/ros2-noble.list' if d.getVar('RF_ROS2_MODULES') else ''}"
THIRD_PARTY_APT_KEYS:append = "${@' file://ros-archive-keyring.gpg' if d.getVar('RF_ROS2_MODULES') else ''}"
