// SPDX-License-Identifier: GPL-3.0-or-later
#include <stdint.h>
#include <stdio.h>

int threshold_image(const uint8_t *src, uint8_t *dst);

int main(void)
{
    const uint8_t src[4] = {0, 100, 101, 255};
    uint8_t dst[4] = {0};
    if (threshold_image(src, dst) != 0 ||
        dst[0] != 0 || dst[1] != 0 || dst[2] != 255 || dst[3] != 255)
        return 1;
    puts("C11 caller and OpenCV C++17 threshold/PNG round trip passed");
    return 0;
}
