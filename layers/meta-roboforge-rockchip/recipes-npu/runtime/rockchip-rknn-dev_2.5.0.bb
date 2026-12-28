# SPDX-License-Identifier: GPL-3.0-or-later
DESCRIPTION = "RKNN C API for native consumers"
require rknn.inc
DEPENDS = "rockchip-rknn-runtime"
DEBIAN_DEPENDS = "rockchip-rknn-runtime (= ${CHANGELOG_V})"
NPU_ASSET = "rknpu2/runtime/Linux/librknn_api/include/rknn_api.h"
NPU_DESTINATION = "include/rknn_api.h"
SRC_URI[asset.sha256sum] = "2d4160cd868efd7b83a72587e411c16d6972da5876e067bd73665cea778ce666"
