# SPDX-License-Identifier: GPL-3.0-or-later
DESCRIPTION = "RK3588 RKNN inference runtime"
require rknn.inc
require runtime.inc
NPU_ASSET = "rknpu2/runtime/Linux/librknn_api/aarch64/librknnrt.so"
NPU_DESTINATION = "lib/aarch64-linux-gnu/librknnrt.so"
SRC_URI[asset.sha256sum] = "4b6cc575bedf8952b13db4b1190fa3b3d2ac213f00be774ff6ccd19d651970c0"
