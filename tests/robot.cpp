// SPDX-License-Identifier: GPL-3.0-or-later
// Exercise target C++ libraries without initializing hardware or DDS discovery.
#include <opencv2/imgproc.hpp>
#include <rclcpp/time.hpp>
#include <iostream>

int main()
{
    const rclcpp::Time stamp(1, 42, RCL_ROS_TIME);
    cv::Mat image = (cv::Mat_<unsigned char>(1, 2) << 0, 155);
    cv::threshold(image, image, 100, 255, cv::THRESH_BINARY);
    if (stamp.nanoseconds() != 1000000042 || image.at<unsigned char>(0, 1) != 255)
        return 1;
    std::cout << "C++17: rclcpp time and OpenCV threshold passed\n";
}
