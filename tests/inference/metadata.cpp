// SPDX-License-Identifier: GPL-3.0-or-later
// Annotate upstream of the consumer, independent of the appsink pull API.
#include <dlfcn.h>
#include <gst/app/gstappsink.h>
#include <rkrobot/frame-meta.h>
#include <rkrobot/sensor-frame.h>

static GstPadProbeReturn annotate(GstPad *, GstPadProbeInfo *info, gpointer)
{
    auto *buffer = gst_buffer_make_writable(GST_PAD_PROBE_INFO_BUFFER(info));
    GST_PAD_PROBE_INFO_DATA(info) = buffer;
    const RkrobotCameraFrame id{"front", "epoch", 9007199254740993ULL, "v1",
                                "publication", "monotonic", 500, nullptr};
    const RkrobotImuSample raw{111, {1, 2, -3}, {-4, 5, 6}};
    const RkrobotSensorFrame sensor{100, 120, 1, 2, RKROBOT_SENSOR_SCALE_VENDOR_UNVERIFIED,
                                    1, &raw};
    g_assert(rkrobot_camera_frame_meta_add(buffer, &id, nullptr));
    g_assert(rkrobot_sensor_frame_meta_add(buffer, &sensor, nullptr));
    return GST_PAD_PROBE_OK;
}

extern "C" void gst_app_sink_set_caps(GstAppSink *sink, const GstCaps *caps)
{
    auto set_caps = reinterpret_cast<decltype(&gst_app_sink_set_caps)>(
        dlsym(RTLD_NEXT, "gst_app_sink_set_caps"));
    set_caps(sink, caps);
    auto *pad = gst_element_get_static_pad(GST_ELEMENT(sink), "sink");
    gst_pad_add_probe(pad, GST_PAD_PROBE_TYPE_BUFFER, annotate, nullptr, nullptr);
    gst_object_unref(pad);
}
