# SPDX-License-Identifier: GPL-3.0-or-later
# Noble arm64 ships split OpenCV 4.6 runtime libraries.
DISTRO_APT_SOURCES:arm64 = "conf/distro/noble-universe-arm64.list"
IMAGE_PREINSTALL:append = " ${@' '.join('libopencv-' + c + '406t64' for c in d.getVar('RF_FEATURE_OPENCV_COMPONENTS').split())}"
IMAGE_PREINSTALL:append = "${@' python3-opencv' if d.getVar('RF_FEATURE_OPENCV_PYTHON') == '1' else ''}"
IMAGE_PREINSTALL:append = "${@' libopencv-dev' if d.getVar('RF_FEATURE_OPENCV_DEVELOPMENT') == '1' else ''}"
