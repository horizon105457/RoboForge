# SPDX-License-Identifier: GPL-3.0-or-later
DESCRIPTION = "RK3588 DDR and BL31 build inputs for U-Boot"
COMPATIBLE_MACHINE = "^rk3588$"
require rkbin.inc

# Both older commits must be reachable from the pinned upstream history.
BB_GIT_SHALLOW = "0"
RK_DDR = "rk3588_ddr_lp4_2112MHz_lp5_2736MHz_v1.08.bin"
RK_DDR_SHA256 = "138a2502bcea0cebe581833790060b21d39a67b603d8e7633d8505bd39adea7b"
RK_BL31 = "rk3588_bl31_v1.34.elf"
RK_BL31_SHA256 = "cebf80ea8f701dc4c8b3c9771383e156eed8b62f2fb764c5217700c223e995a0"
