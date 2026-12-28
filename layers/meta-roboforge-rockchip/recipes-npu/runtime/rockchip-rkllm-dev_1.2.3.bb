# SPDX-License-Identifier: GPL-3.0-or-later
DESCRIPTION = "RKLLM C API for native consumers"
require rkllm.inc
DEPENDS = "rockchip-rkllm"
DEBIAN_DEPENDS = "rockchip-rkllm (= ${CHANGELOG_V})"
NPU_ASSET = "rkllm-runtime/Linux/librkllm_api/include/rkllm.h"
NPU_FILE = "rkllm-${NPU_REV}-rkllm.h"
NPU_DESTINATION = "include/rkllm.h"
SRC_URI[asset.sha256sum] = "75e6b3bb1204575c60970470e2d7851449f0f78010bc7d4ca810dedf3e6e3386"
