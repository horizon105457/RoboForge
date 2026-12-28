# SPDX-License-Identifier: GPL-3.0-or-later
# Bind the recipe name before dpkg evaluates the per-module overrides.
PN := "${BBEXTENDVARIANT}"
inherit roboforge-module
inherit ${@'roboforge-ros2' if d.getVar('PN') in (d.getVar('RF_ROS2_MODULES') or '').split() else ''}
