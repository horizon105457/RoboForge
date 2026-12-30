# SPDX-License-Identifier: GPL-3.0-or-later
require conf/machine/include/rockchip-common.inc
MACHINEOVERRIDES =. "rk3576:"
RF_SOC_FAMILY = "rk3576"
RF_SOC = "rk3576"
require conf/machine/include/rockchip-media.inc
RF_NPU_STACK = "rknpu2"
RF_NPU_CORES = "2"
RF_MODEL_PLATFORM = "rk3576"
RF_ISP = "isp39"
RF_GPU_DRIVER = "panfrost"
MACHINEOVERRIDES =. "${RF_GPU_DRIVER}:${RF_NPU_STACK}:"
RF_RT_PACKAGE = "roboforge-rk3576-realtime"
RF_RT_BOOT = "nohz_full=6-7 irqaffinity=0-5 isolcpus=managed_irq,6-7"
