// SPDX-License-Identifier: GPL-3.0-or-later
// ARM64 test-only implementation of the two synchronous vendor API subsets.
// No hardware or real model execution. Only accept the small test inputs.
#include <stddef.h>
#include <rkllm.h>
#include <rknn_api.h>
#include <cstring>

constexpr int width = 640, height = 416, count = 5460;
static __fp16 predictions[5][count];

int rknn_init(rknn_context *ctx, void *data, uint32_t size, uint32_t, rknn_init_extend *) {
    if (size != 3 || memcmp(data, "abc", 3)) return -1;
    *ctx = 1;
    return 0;
}
int rknn_destroy(rknn_context) { return 0; }
int rknn_set_core_mask(rknn_context, rknn_core_mask mask) {
    return mask == RKNN_NPU_CORE_2 ? 0 : -1;
}
int rknn_query(rknn_context, rknn_query_cmd cmd, void *data, uint32_t) {
    if (cmd == RKNN_QUERY_IN_OUT_NUM) {
        *static_cast<rknn_input_output_num *>(data) = {1, 1};
        return 0;
    }
    auto &t = *static_cast<rknn_tensor_attr *>(data);
    t.type = RKNN_TENSOR_FLOAT16;
    t.dims[0] = 1;
    if (cmd == RKNN_QUERY_NATIVE_INPUT_ATTR) {
        t.fmt = RKNN_TENSOR_NHWC;
        t.n_dims = 4;
        t.dims[1] = height;
        t.dims[2] = width;
        t.dims[3] = 3;
        t.size = t.size_with_stride = height * width * 3 * sizeof(__fp16);
    } else if (cmd == RKNN_QUERY_OUTPUT_ATTR) {
        t.n_dims = 3;
        t.dims[1] = 5;
        t.dims[2] = count;
        t.n_elems = 5 * count;
    } else return -1;
    return 0;
}
int rknn_inputs_set(rknn_context, uint32_t n, rknn_input *in) {
    if (n != 1 || !in->pass_through || in->type != RKNN_TENSOR_FLOAT16 ||
        in->size != width * height * 6 || in->fmt != RKNN_TENSOR_NHWC) return -1;
    auto rgb = static_cast<__fp16 *>(in->buf);
    return rgb[0] == 1 && rgb[1] == 0 && rgb[2] == 0 ? 0 : -1;
}
int rknn_run(rknn_context, rknn_run_extend *ext) { return ext->non_block ? -1 : 0; }
int rknn_outputs_get(rknn_context, uint32_t, rknn_output *out, rknn_output_extend *) {
    // The second overlapping box must be suppressed. The third is below threshold.
    for (int i = 0; i < 3; ++i) {
        predictions[0][i] = i == 2 ? 400 : 100;
        predictions[1][i] = 120;
        predictions[2][i] = 40;
        predictions[3][i] = 60;
        predictions[4][i] = i == 0 ? 0.875f : (i == 1 ? 0.75f : 0.125f);
    }
    out->buf = predictions;
    out->size = sizeof(predictions);
    return 0;
}
int rknn_outputs_release(rknn_context, uint32_t, rknn_output *) { return 0; }

static LLMResultCallback callback;
static bool cleared;
RKLLMParam rkllm_createDefaultParam() { return {}; }
int rkllm_init(LLMHandle *handle, RKLLMParam *param, LLMResultCallback cb) {
    if (param->is_async || param->max_new_tokens != 256) return -1;
    *handle = &cleared;
    callback = cb;
    return 0;
}
int rkllm_clear_kv_cache(LLMHandle, int keep, int *, int *) {
    cleared = !keep;
    return 0;
}
int rkllm_run(LLMHandle, RKLLMInput *input, RKLLMInferParam *param, void *data) {
    if (!cleared || param->keep_history || !strstr(input->prompt_input, "<|im_start|>user")) return -1;
    cleared = false;
    RKLLMResult result{};
    result.text = "fixture response";
    callback(&result, data, RKLLM_RUN_NORMAL);
    callback(&result, data, RKLLM_RUN_FINISH);
    return 0;
}
int rkllm_destroy(LLMHandle) { return 0; }
