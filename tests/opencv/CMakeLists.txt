# SPDX-License-Identifier: GPL-3.0-or-later
cmake_minimum_required(VERSION 3.16)
project(roboforge_opencv_check LANGUAGES C CXX)

find_package(OpenCV 4 CONFIG REQUIRED COMPONENTS core imgproc imgcodecs videoio calib3d)
find_package(PkgConfig REQUIRED)
pkg_check_modules(CV REQUIRED IMPORTED_TARGET opencv4)

enable_testing()
foreach(discovery IN ITEMS cmake pkgconfig)
    add_executable(check-${discovery} main.c vision.cpp)
    target_compile_features(check-${discovery} PRIVATE c_std_11 cxx_std_17)
    add_test(NAME ${discovery} COMMAND check-${discovery})
endforeach()
target_link_libraries(check-cmake PRIVATE ${OpenCV_LIBS})
target_link_libraries(check-pkgconfig PRIVATE PkgConfig::CV)
install(TARGETS check-cmake check-pkgconfig RUNTIME DESTINATION libexec/roboforge-opencv-check)
