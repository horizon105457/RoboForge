// SPDX-License-Identifier: GPL-3.0-or-later
#include <opencv2/calib3d.hpp>
#include <opencv2/imgcodecs.hpp>
#include <opencv2/imgproc.hpp>
#include <opencv2/videoio.hpp>
#include <algorithm>
#include <cstdint>
#include <vector>

// Keep exceptions and C++ objects on the C++ side of the example ABI.
extern "C" int threshold_image(const std::uint8_t *src, std::uint8_t *dst) noexcept
{
    try {
        cv::Mat pixels(2, 2, CV_8UC1);
        std::copy_n(src, 4, pixels.ptr());
        cv::Mat mask;
        cv::threshold(pixels, mask, 100, 255, cv::THRESH_BINARY);
        std::vector<uchar> png;
        if (!cv::imencode(".png", mask, png))
            return 1;
        cv::Mat output(2, 2, CV_8UC1, dst);
        cv::imdecode(png, cv::IMREAD_GRAYSCALE).copyTo(output);
        return 0;
    } catch (...) {
        return 1;
    }
}
