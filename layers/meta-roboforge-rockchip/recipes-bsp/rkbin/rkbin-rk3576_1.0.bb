# SPDX-License-Identifier: GPL-3.0-or-later
DESCRIPTION = "RK3576 generic DDR and BL31 compile inputs"
COMPATIBLE_MACHINE = "^rk3576-soc$"
require rkbin.inc

RK_DDR = "rk3576_ddr_lp4_2112MHz_lp5_2736MHz_v1.13.bin"
RK_DDR_SHA256 = "f697151bdd09d31bf7a1e49d63796a6a200e81bf8f9a766c2e95c840e88fc0ce"
RK_BL31 = "rk3576_bl31_v1.25.elf"
RK_BL31_SHA256 = "a709eb309746a46c192405fe95b725a668c20ee05b134478838a69e723bfafb2"
