# SPDX-License-Identifier: GPL-3.0-or-later
DISTRO_ARCH = "arm64"
MACHINEOVERRIDES =. "rockchip:"
PREFERRED_PROVIDER_virtual/kernel = "linux-rockchip"
KERNEL_DEFCONFIG = "rockchip_linux_defconfig"
# The package suffix must match make kernelrelease, including LOCALVERSION.
RF_KERNEL_SERIES ?= "6.12"
RF_KERNEL_VERSION ?= "6.12.69"
RF_KERNEL_FLAVOUR = "rf-${RF_SOC_FAMILY}"
# Ubuntu assigns "generic" after the machine has been parsed.
KERNEL_NAME:forcevariable = "${RF_KERNEL_VERSION}-${RF_KERNEL_FLAVOUR}-${RF_KERNEL_PROFILE}"
KERNEL_FILE = "vmlinuz"
