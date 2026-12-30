# SPDX-License-Identifier: GPL-3.0-or-later
# RKNPU2 runtimes. Application selection stays in the product.
IMAGE_INSTALL:append:rknpu2 = " rockchip-npu-access"
IMAGE_INSTALL:append:rknpu2 = "${@' rockchip-rknn-runtime' if d.getVar('RF_FEATURE_NPU_RKNN') == '1' else ''}"
IMAGE_INSTALL:append:rknpu2 = "${@' rockchip-rkllm' if d.getVar('RF_FEATURE_NPU_RKLLM') == '1' else ''}"
RF_DEVICE_GROUPS:append:rknpu2 = " rknpu render"
IMAGE_INSTALL:append:rknpu2 = "${@' rockchip-rknn-dev' if d.getVar('RF_FEATURE_NPU_DEVELOPMENT') == d.getVar('RF_FEATURE_NPU_RKNN') == '1' else ''}"
IMAGE_INSTALL:append:rknpu2 = "${@' rockchip-rkllm-dev' if d.getVar('RF_FEATURE_NPU_DEVELOPMENT') == d.getVar('RF_FEATURE_NPU_RKLLM') == '1' else ''}"
IMAGE_INSTALL:append:rknpu2 = "${@' rockchip-rknn-lite2' if d.getVar('RF_FEATURE_NPU_PYTHON') == '1' else ''}"

python () {
    if d.getVar("RF_NPU_STACK") != "rknpu2":
        bb.fatal("Unsupported NPU stack for this machine")
    if d.getVar("RF_FEATURE_NPU_PYTHON") == "1" and d.getVar("RF_FEATURE_NPU_RKNN") != "1":
        bb.fatal("NPU Python bindings require RKNN")
}
