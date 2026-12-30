# SPDX-License-Identifier: GPL-3.0-or-later
# Sourced by tests/native.sh when the carrier is installed.
# Both variants use one carrier. Only the product selects RT and the pin mux.
loader=$(./build.sh fixture show cm5 u-boot-rockchip)
expect "$loader" rfminicore
for product in cm5 cm5-robot-rt; do
    profile=standard
    mux=uart1
    if [[ $product == cm5-robot-rt ]]; then
        profile=rt
        mux=i2c5
    fi
    name="6.12.69-rf-rk3588-$profile"
    metadata=$(./build.sh fixture show "$product")
    expect "$metadata" 'MACHINE="orangepi-cm5-minicore-v2"'
    expect "$metadata" 'RF_SOC="rk3588s"'
    expect "$metadata" 'RF_SOC_FAMILY="rk3588"'
    package="linux-dtb-orangepi-cm5-minicore-v2-$mux-$name"
    expect "$metadata" "DTB_FILES=\"rockchip/$mux/rk3588s-orangepi-cm5-minicore.dtb\""
    packages=$(grep '^ROOTFS_PACKAGES=' <<< "$metadata" | cut -d '"' -f 2)
    expect " $packages " " $package "
    [[ $packages != *roboforge-boot-* ]]
    expect "$metadata" "KERNEL_IMAGE_PKG=\"linux-image-$name\""
    expect "$metadata" 'generate-initrd'
    expect "$metadata" 'initramfs-tools'
    [[ $metadata != *linux-image-generic* ]]
    kernel=$(./build.sh fixture show "$product" linux-rockchip)
    expect "$kernel" "KERNEL_NAME_PROVIDED=\"$name\""
    dtb=$(./build.sh fixture show "$product" linux-dtb-rockchip)
    expect "$dtb" "RF_BSP_VARIANT=\"$mux\""
    expect "$dtb" "RF_DTB_PACKAGE=\"$package\""
    linux_pin=$(grep -E '^SRCREV="[0-9a-f]{40}"$' <<< "$kernel")
    expect "$dtb" "$linux_pin"
    expect "$dtb" "rk3588s-orangepi-cm5-minicore*.dtsi $mux/*"
    expect "$kernel" "LINUX_VERSION_EXTENSION=\"-rf-rk3588-$profile\""
    [[ $dtb != *cm5-base/* ]]
    expect "$kernel" 'KERNEL_DEFCONFIG="rockchip_linux_defconfig"'
    ./build.sh fixture plan "$product"
done
expect "$loader" 'RF_UBOOT_POLICY="unattended"'
expect "$loader" 'RF_BOOTDELAY="-2"'
expect "$loader" 'RF_BOOT_TARGETS="mmc1 mmc0"'
expect "$loader" 'RF_BOOTFLOW_FLAGS="-bG"'
expect "$loader" 'U_BOOT_CONFIG="orangepi-cm5-rk3588s_defconfig"'
expect "$loader" 'U_BOOT_BIN_INSTALL="idbloader.img u-boot.itb"'
./build.sh fixture plan cm5 u-boot-rockchip

# Exercise the Wic graph without assembling a disk image.
metadata=$(./build.sh fixture show cm5-robot-rt-emmc)
expect "$metadata" 'IMAGE_FSTYPES="wic"'
expect "$metadata" 'WKS_FILE="rockchip-emmc.wks.in"'
expect "$metadata" 'u-boot-orangepi-cm5-minicore-v2'
expect "$metadata" 'DISTRO_APT_SOURCES="conf/distro/noble-base-arm64.list"'
expect "$metadata" 'KERNEL_IMAGE_PKG="linux-rf-orangepi-cm5-minicore-v2-i2c5-6.12-rt"'
packages=$(grep '^ROOTFS_PACKAGES=' <<< "$metadata" | cut -d '"' -f 2)
expect " $packages " ' linux-rf-orangepi-cm5-minicore-v2-i2c5-6.12-rt '
[[ $packages != *roboforge-boot-* ]]
[[ $packages != *dosfstools* && $packages != *-extlinux* ]]
./build.sh fixture plan cm5-robot-rt-emmc

metadata=$(./build.sh show full --board RK3588s-opiCM5-minicoreV2)
expect_gpu "$metadata" panthor
for item in rfminicore 'RF_BSP_VARIANT="i2c5"' roboforge-cm5-imu minicore-network camera-iq-ov13855 \
            rk-camio-full roboforge-cm5-realtime rkrobot-yolo rkrobot-llm; do
    expect "$metadata" "$item"
done
./build.sh plan full --board RK3588s-opiCM5-minicoreV2
