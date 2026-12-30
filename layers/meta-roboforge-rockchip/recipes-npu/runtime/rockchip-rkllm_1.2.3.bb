# SPDX-License-Identifier: GPL-3.0-or-later
DESCRIPTION = "RKNPU2 RKLLM text inference runtime"
require rkllm.inc
require runtime.inc
DEBIAN_DEPENDS:append = ", libgomp1"
NPU_ASSET = "rkllm-runtime/Linux/librkllm_api/aarch64/librkllmrt.so"
NPU_FILE = "rkllm-${NPU_REV}-librkllmrt.so"
NPU_DESTINATION = "lib/aarch64-linux-gnu/librkllmrt.so"
SRC_URI[asset.sha256sum] = "bbcf28a8666b9fbf7361d6aad892b957920f6ea92400c074899b48f4c5b2c96f"
