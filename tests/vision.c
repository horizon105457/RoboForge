// SPDX-License-Identifier: GPL-3.0-or-later
// Exercise target C ABIs without installing headers or test binaries in the WIC.
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

static void *library(const char *name)
{
    void *handle = dlopen(name, RTLD_NOW | RTLD_LOCAL);
    if (!handle) {
        fprintf(stderr, "%s\n", dlerror());
        exit(EXIT_FAILURE);
    }
    return handle;
}

static void *symbol(void *handle, const char *name)
{
    void *address = dlsym(handle, name);
    if (!address) {
        fprintf(stderr, "Missing %s\n", name);
        exit(EXIT_FAILURE);
    }
    return address;
}

static void opencv(void)
{
    void *core = library("libopencv_core.so.406");
    void *img = library("libopencv_imgproc.so.406");
    void *(*create)(int, int, int) = symbol(core, "cvCreateMat");
    void (*set)(void *, int, int, double) = symbol(core, "cvSetReal2D");
    double (*get)(const void *, int, int) = symbol(core, "cvGetReal2D");
    void (*release)(void **) = symbol(core, "cvReleaseMat");
    double (*threshold)(const void *, void *, double, double, int) =
        symbol(img, "cvThreshold");

    void *pixels = create(1, 2, 0);  // CV_8UC1
    set(pixels, 0, 0, 30);
    set(pixels, 0, 1, 180);
    threshold(pixels, pixels, 100, 255, 0);  // CV_THRESH_BINARY
    if (get(pixels, 0, 0) != 0 || get(pixels, 0, 1) != 255) {
        fputs("OpenCV threshold mismatch\n", stderr);
        exit(EXIT_FAILURE);
    }
    release(&pixels);
    puts("OpenCV: [30, 180] -> [0, 255]");
}

static void pipeline(void)
{
    void *gst = library("libgstreamer-1.0.so.0");
    void (*init)(int *, char ***) = symbol(gst, "gst_init");
    void *(*load)(const char *, void **) = symbol(gst, "gst_plugin_load_file");
    void *(*parse)(const char *, void **) = symbol(gst, "gst_parse_launch");
    int (*state)(void *, int) = symbol(gst, "gst_element_set_state");
    void *(*bus)(void *) = symbol(gst, "gst_element_get_bus");
    void *(*wait)(void *, uint64_t, int) = symbol(gst, "gst_bus_timed_pop_filtered");
    void (*unref)(void *) = symbol(gst, "gst_object_unref");
    void (*free_msg)(void *) = symbol(gst, "gst_message_unref");

    init(NULL, NULL);
    if (!load("./libgstcoreelements.so", NULL) || !load("./libgstvideotestsrc.so", NULL)) {
        fputs("Cannot load GStreamer test elements\n", stderr);
        exit(EXIT_FAILURE);
    }
    void *pipe = parse("videotestsrc num-buffers=3 ! fakesink sync=false", NULL);
    if (!pipe || !state(pipe, 4)) {  // GST_STATE_PLAYING
        fputs("GStreamer pipeline start failed\n", stderr);
        exit(EXIT_FAILURE);
    }
    void *queue = bus(pipe);
    void *eos = wait(queue, UINT64_C(10000000000), 1);  // GST_MESSAGE_EOS
    if (!eos) {
        fputs("GStreamer did not reach EOS\n", stderr);
        exit(EXIT_FAILURE);
    }
    free_msg(eos);
    state(pipe, 1);
    unref(queue);
    unref(pipe);
    puts("GStreamer: videotestsrc -> fakesink, EOS");
}

int main(void)
{
    opencv();
    pipeline();
    // MPP may try to detect the SoC on load. Do not start a codec.
    void *plugin = library("./libgstrockchipmpp.so");
    const void *(*descriptor)(void) = symbol(plugin, "gst_plugin_rockchipmpp_get_desc");
    if (!descriptor())
        return EXIT_FAILURE;
    puts("Rockchip: plugin loaded, descriptor available (no device test)");
    return EXIT_SUCCESS;
}
