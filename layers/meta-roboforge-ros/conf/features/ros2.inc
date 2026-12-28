# SPDX-License-Identifier: GPL-3.0-or-later
# The distribution selects native Debian packages. No camera dependency.
DISTRO_APT_SOURCES:arm64 = "conf/distro/noble-universe-arm64.list"
RF_RMW_zenoh = "rmw_zenoh_cpp"
RF_RMW_fastdds = "rmw_fastrtps_cpp"
RF_RMW_cyclonedds = "rmw_cyclonedds_cpp"
RF_RMW = "${@d.getVar('RF_RMW_' + d.getVar('RF_FEATURE_ROS2_DDS_DEFAULT')) or ''}"

def rf_ros_packages(d):
    def option(name):
        return d.getVar("RF_FEATURE_ROS2_" + name)
    if option("DISTRIBUTION") != "jazzy":
        bb.fatal("This Noble ROS provider supports Jazzy")
    choices = option("DDS_IMPLEMENTATIONS").split()
    if option("DDS_DEFAULT") not in choices:
        bb.fatal("Select the default DDS implementation in dds.implementations")
    packages = ["ros-base", "rcl", "rclcpp", "rosbag2", "xacro", "robot-state-publisher"]
    if option("FOXGLOVE") == "1":
        packages.append("foxglove-bridge")
    for key in choices:
        rmw = d.getVar("RF_RMW_" + key)
        if not rmw:
            bb.fatal("Unsupported DDS implementation: " + key)
        packages.append(rmw.replace("_", "-"))
    if option("CONTROL_ENABLED") == "1":
        packages.append("ros2-control")
        if option("CONTROL_CONTROLLERS") == "1":
            packages.append("ros2-controllers")
    if option("PYTHON") == "1":
        packages.append("rclpy")
    if option("DEVELOPMENT") == "1":
        packages.append("ament-cmake")
    for name in ("cv_bridge", "image_transport"):
        if option("VISION_" + name.upper()) == "1":
            packages.append(name.replace("_", "-"))
    return " ".join("ros-jazzy-" + pkg for pkg in packages)

IMAGE_PREINSTALL:append = " ${@rf_ros_packages(d)}"
IMAGE_PREINSTALL:append = "${@' python3-colcon-common-extensions python3-rosdep' if d.getVar('RF_FEATURE_ROS2_DEVELOPMENT') == '1' else ''}"
