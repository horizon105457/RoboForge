#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Exercise kas includes and the pinned BitBake parser, without executing tasks.
set -euo pipefail
cd -- "$(dirname -- "$0")/.."

expect() {
    if ! grep -Fq -- "$2" <<< "$1"; then
        printf 'Missing from native metadata: %s\n%s\n' "$2" "$1" >&2
        exit 1
    fi
}

expect_gpu() {
    local metadata=$1 driver=$2 item
    expect "$metadata" "RF_GPU_DRIVER=\"$driver\""
    for item in libgl1-mesa-dri libegl-mesa0 libgbm1; do
        expect "$metadata" "$item"
    done
    grep -Eq '^RF_FEATURES="([^"]* )?gpu( |")' <<< "$metadata"
    grep -Eq '^RF_LOGIN_GROUPS="([^"]* )?render( |")' <<< "$metadata"
    if [[ $driver == panthor ]]; then
        expect "$metadata" rockchip-gpu-firmware
    else
        [[ $metadata != *rockchip-gpu-firmware* && $metadata != *panthor* ]]
    fi
}

telemetry_pin() {
    python3 -B -c 'import json, shlex, sys
line = next(line for line in sys.stdin if line.startswith("RF_MODULE_INPUTS="))
print(json.loads(shlex.split(line)[0].split("=", 1)[1])["telemetry-agent"]["source"]["commit"])' <<< "$1"
}

case ${1:-all} in
    community) products=(minimal) ;;
    full) products=(full) ;;
    all) products=(minimal full) ;;
    *) echo 'Expected community, full or all' >&2; exit 2 ;;
esac

if [[ ${1:-all} == all ]]; then
    for product in base telemetry; do
        metadata=$(./build.sh fixture show "$product")
        expect "$metadata" 'DISTRO="ubuntu-noble"'
        expect "$metadata" 'DISTRO_ARCH="arm64"'
        expect "$metadata" 'KERNEL_IMAGE_PKG=""'
        [[ $metadata != *generate-initrd* && $metadata != *rk3588* ]]
        expect "$metadata" 'IMAGE_FSTYPES="tar"'
        expect "$metadata" "DEPLOY_DIR_IMAGE=\"/work/build/tmp/deploy/images/rootfs-arm64\""
        expect "$metadata" 'conf/distro/ubuntu-transitions.pref'
        expect "$metadata" '--no-install-recommends'
        if [[ $product == base ]]; then
            expect "$metadata" 'conf/distro/noble-base-arm64.list'
            expect "$metadata" 'systemd-sysv'
            [[ $metadata != *telemetry-agent* ]]
        else
            expect "$metadata" 'conf/distro/noble-base-arm64.list'
            expect "$metadata" 'telemetry-agent'
            recipe=$(./build.sh fixture show telemetry telemetry-agent)
            expect "$recipe" 'RF_MODULE_FILE="roboforge-apps.bb"'
            expect "$recipe" 'PN="telemetry-agent"'
            expect "$recipe" 'DEBIAN_SOURCE="telemetry-agent"'
            expect "$recipe" 'LICENSE="MIT"'
            expect "$recipe" 'DPKG_ARCH="all"'
            expect "$recipe" 'ISAR_CROSS_COMPILE="0"'
            pin=$(telemetry_pin "$recipe")
            expect "$recipe" 'RF_GIT_BRANCH="main"'
            expect "$recipe" "RF_GIT_REV=\"$pin\""
            expect "$recipe" "SRCREV=\"$pin\""
        fi
        ./build.sh fixture plan "$product"
    done

    recipe=$(./build.sh fixture show telemetry-dev telemetry-agent)
    pin=$(telemetry_pin "$recipe")
    expect "$recipe" 'RF_MODULE_FILE="roboforge-apps.bb"'
    expect "$recipe" 'RF_GIT_BRANCH="main"'
    expect "$recipe" "RF_GIT_REV=\"$pin\""
    expect "$recipe" "SRCREV=\"$pin\""
    ./build.sh fixture plan telemetry-dev

    if [[ -d layers/meta-minicore ]]; then
        source tests/native-minicore.sh
    fi
    if [[ -f layers/meta-yr7635/conf/layer.conf ]]; then
        metadata=$(./build.sh fixture show yr7635-main-v20)
        for item in 'MACHINE="yr7635-main-v20"' 'RF_SOM="yr7635-core"' 'IMAGE_FSTYPES="wic"' \
                    'WKS_FILE="rockchip-combined.wks.in"' 'RF_SPLIT_BOOT="1"' 'RF_UBOOT_POLICY="emmc"' \
                    'KERNEL_IMAGE_PKG="linux-rf-yr7635-main-v20-6.12-standard"' \
                    'DTB_FILES="rockchip/rk3576-yr7635-main-v20.dtb"' 'u-boot-yr7635-main-v20' \
                    'RF_BOOT_PARAMETERS="rootwait rw console=ttyFIQ0,1500000n8 earlycon=uart8250,mmio32,0x2ad40000"'; do
            expect "$metadata" "$item"
        done
        [[ $metadata != *rk3588* && $metadata != *orangepi* && $metadata != *isolcpus* ]]
        loader=$(./build.sh fixture show yr7635-main-v20 u-boot-rockchip)
        expect "$loader" 'U_BOOT_BIN_INSTALL="u-boot-rockchip.bin"'
        expect "$loader" 'RF_BOOTDELAY="-2"'
        ./build.sh fixture plan yr7635-main-v20

        metadata=$(./build.sh show full-yr7635)
        for item in 'MACHINE="yr7635-main-v20"' 'RF_SOC="rk3576"' 'RF_UBOOT_POLICY="emmc"' \
                    'KERNEL_NAME="6.12.69-rf-rk3576-rt"' 'RF_FEATURE_DESKTOP_MODE="gnome"' \
                    'RF_SSH_PASSWORD="1"' 'RF_SSH_HOST_MODE="firstboot"' 'RF_SSH_LOGIN_MODE="build"' \
                    gdm3 gnome-shell ros-jazzy-ros-base docker.io libopencv-dev libgstreamer1.0-dev \
                    dronecan-tool telemetry-agent nm-network-access; do
            expect "$metadata" "$item"
        done
        for item in rk3588 orangepi isolcpus rockchip-gpu rockchip-rknn rk-camio rkrobot-llm rkrobot-yolo gstreamer1.0-rockchip; do
            [[ $metadata != *"$item"* ]] || { echo "Unexpected YR7635 input: $item" >&2; exit 1; }
        done
        ./build.sh plan full-yr7635
        meta=$(./build.sh show full-yr7635 linux-rockchip-meta)
        expect "$meta" 'DEBIAN_PROVIDES="roboforge-board-boot, rockchip-rga-abi (= 1.3.13)"'
        expect "$meta" 'linux-image-6.12.69-rf-rk3576-rt (= 6.12.69+rfr11)'
        meta=$(./build.sh fixture show yr7635-main-v20 linux-rockchip-meta)
        expect "$meta" 'DEBIAN_PROVIDES="roboforge-board-boot"'
        metadata=$(./build.sh fixture show yr7635-isolated)
        expect "$metadata" 'earlycon=uart8250,mmio32,0x2ad40000 nohz_full=6-7 irqaffinity=0-5 isolcpus=managed_irq,6-7'
        expect "$metadata" 'roboforge-rk3576-realtime'
        [[ $metadata != *roboforge-cm5-realtime* ]]
        ./build.sh fixture plan yr7635-isolated
        metadata=$(./build.sh fixture show yr7635-npu)
        for item in 'RF_NPU_STACK="rknpu2"' 'RF_MODEL_PLATFORM="rk3576"' 'RF_NPU_CORES="2"' rockchip-npu-access \
                    rockchip-rknn-runtime rockchip-rknn-lite2 rockchip-rknn-dev rockchip-rkllm rockchip-rkllm-dev; do
            expect "$metadata" "$item"
        done
        [[ $metadata != *rkrobot-yolo* && $metadata != *rkrobot-llm* ]]
        ./build.sh fixture plan yr7635-npu
        metadata=$(./build.sh fixture show yr7635-media)
        for item in librockchip-mpp1 rockchip-rga-runtime rockchip-rga-dev gstreamer1.0-rockchip1; do
            expect "$metadata" "$item"
        done
        [[ $metadata != *rk-camio* && $metadata != *rockchip-gpu-firmware* ]]
        ./build.sh fixture plan yr7635-media
        metadata=$(./build.sh fixture show yr7635-gpu)
        expect_gpu "$metadata" panfrost
        ./build.sh fixture plan yr7635-gpu
        metadata=$(./build.sh fixture show yr7635-camio)
        for item in rk-camio-preview rkrobot-scam-source rkrobot-camera-dev; do
            expect "$metadata" "$item"
        done
        [[ $metadata != *rk-camio-full* && $metadata != *rk-camio-rga* && $metadata != *isp30* ]]
        expect "$metadata" 'RF_ISP="isp39"'
        ./build.sh fixture plan yr7635-camio
    fi

    # The framework resolves the product once; verify the actual BitBake values.
    for product in cm5-robot cm5-vision; do
        metadata=$(./build.sh fixture show "$product")
        expect "$metadata" 'WKS_FILE="rockchip-sdmmc.wks.in"'
        expect "$metadata" 'RF_BSP_VARIANT="base"'
        expect "$metadata" 'RF_UBOOT_POLICY="unattended"'
        expect "$metadata" 'RF_KERNEL_PROFILE="rt"'
        expect "$metadata" 'DISTRO_APT_SOURCES="conf/distro/noble-universe-arm64.list conf/distro/ros2-noble.list"'
        expect "$metadata" 'libopencv-dev'
        expect "$metadata" 'build-essential cmake pkg-config'
        expect "$metadata" 'RF_HOSTNAME="robot"'
        expect "$metadata" 'RF_MDNS="1"'
        expect "$metadata" 'RF_RMW="rmw_cyclonedds_cpp"'
        for pkg in python3-opencv ros-jazzy-ros-base ros-jazzy-rclpy ros-jazzy-rclcpp \
                   ros-jazzy-ros2-control linux-firmware-realtek roboforge-cm5-realtime docker.io docker-compose-v2 avahi-daemon libnss-mdns; do
            expect "$metadata" "$pkg"
        done
        if [[ $product == cm5-vision ]]; then
            expect "$metadata" 'RF_FEATURES="realtime multimedia gstreamer opencv ros2 docker"'
            expect "$metadata" 'librockchip-mpp1 rockchip-rga-runtime gstreamer1.0-rockchip1'
            expect "$metadata" 'libopencv-core406t64'
            expect "$metadata" 'gstreamer1.0-plugins-good'
        else
            expect "$metadata" 'RF_FEATURES="realtime opencv ros2 docker"'
            [[ $metadata != *rockchip-rga-runtime* && $metadata != *gstreamer1.0-rockchip1* ]]
        fi
        ./build.sh fixture plan "$product"
    done
fi

if [[ ${1:-all} != full ]]; then
    for profile in standard rt; do
        metadata=$(./build.sh fixture show "rk3576-$profile")
        for item in 'PN="linux-rockchip"' 'RF_SOC_FAMILY="rk3576"' 'RF_SOC="rk3576"' \
                    "KERNEL_NAME_PROVIDED=\"6.12.69-rf-rk3576-$profile\"" 'KERNEL_IMAGE_PKG=""'; do
            expect "$metadata" "$item"
        done
        [[ $metadata != *orangepi* && $metadata != *rk3588* && $metadata != *roboforge-cm5* && $metadata != *isolcpus* &&
           $metadata == *'RF_NPU_STACK="rknpu2"'* && $metadata == *'RF_GPU_DRIVER="panfrost"'* && $metadata == *'RF_ISP="isp39"'* ]]
        ./build.sh fixture plan "rk3576-$profile"
    done
    loader=$(./build.sh fixture show rk3576-standard u-boot-rockchip)
    expect "$loader" 'PV="2026.01"'
    expect "$loader" 'U_BOOT_CONFIG="generic-rk3576_defconfig"'
    expect "$loader" 'rkbin-rk3576'
    [[ $loader != *rk3588* && $loader != *orangepi* ]]
    ./build.sh fixture plan rk3576-standard u-boot-rockchip
    metadata=$(./build.sh fixture show robot-runtime)
    expect "$metadata" 'RF_UBOOT_POLICY="unattended"'
    for item in 'RF_FEATURES="realtime ros2"' 'RF_RMW="rmw_cyclonedds_cpp"' ros-jazzy-ros-base \
                ros-jazzy-ros2-control ros-jazzy-ros2-controllers roboforge-cm5-realtime can-utils; do
        expect "$metadata" "$item"
    done
    for item in rockchip-rkaiq rockchip-rknn rockchip-rkllm rk-camio gnome-shell docker.io; do
        [[ $metadata != *"$item"* ]] || { echo "Unexpected runtime package: $item" >&2; exit 1; }
    done
    expect "$metadata" "nohz_full=6-7 irqaffinity=0-5 isolcpus=managed_irq,6-7"
    ./build.sh fixture plan robot-runtime
fi

# The two CM5 Base products share their boot chain and maintenance layer.
for product in "${products[@]}"; do
    metadata=$(./build.sh show "$product")
    for item in 'IMAGE_FSTYPES="wic"' 'RF_KERNEL_PROFILE="rt"' 'RF_SPLIT_BOOT="1"' \
                'KERNEL_IMAGE_PKG="linux-rf-orangepi-cm5-base-6.12-rt"' 'KERNEL_NAME="6.12.69-rf-rk3588-rt"' \
                'RF_MDNS="1"' 'RF_NM_NETWORK_ACCESS="1"' 'RF_USER="robot"' 'RF_SUDO="passwordless"' \
                'RF_SSH_HOST_MODE="firstboot"' 'RF_SSH_LOGIN_MODE="build"' 'RF_SSH_PASSWORD="1"' ' proxy-manager ' nm-network-access; do
        expect "$metadata" "$item"
    done
    expect "$metadata" 'MACHINE="orangepi-cm5-base"'
    expect "$metadata" 'RF_SOC_FAMILY="rk3588"'
    expect "$metadata" 'RF_SOC="rk3588s"'
    expect "$metadata" 'RF_SOM="orangepi-cm5"'
    expect "$metadata" 'linux-dtb-orangepi-cm5-base-6.12.69-rf-rk3588-rt'
    expect "$metadata" 'initramfs-tools'
    expect "$metadata" 'RF_UBOOT_POLICY="standard"'
    expect "$metadata" 'RF_TIMEZONE="UTC"'
    expect "$metadata" 'RF_LOCALE="C.UTF-8"'
    expect "$metadata" 'BB_STRICT_CHECKSUM="1"'
    meta=$(./build.sh show "$product" linux-rockchip-meta)
    expect "$meta" 'DEBIAN_PROVIDES="roboforge-board-boot, rockchip-rga-abi (= 1.3.13)"'
    dtb=$(./build.sh show "$product" linux-dtb-rockchip)
    expect "$dtb" 'RF_DTS_FILES="cm5-core/*.dtsi cm5-base/*"'
    [[ $dtb != *rfminicore* ]]
    expect "$metadata" 'DTB_FILES="rockchip/base/rk3588s-orangepi-cm5-base.dtb"'
    [[ $metadata != *roboforge-boot-* && $metadata != *minicore* &&
       $metadata != *roboforge-cm5-imu* && $metadata != *camera-iq-ov13855* ]]
    if [[ $product == minimal ]]; then
        expect "$metadata" 'RF_HOME_MODELS="0"'
        [[ $metadata != *ros-jazzy* && $metadata != *docker.io* && $metadata != *rkrobot-yolo* && $metadata != *telemetry-agent* ]]
    else
        expect "$metadata" 'RF_HOME_MODELS="1"'
        expect_gpu "$metadata" panthor
        for item in 'RF_ISP="isp30"' 'RF_NPU_CORES="3"' 'RF_NPU_STACK="rknpu2"' \
                    'RF_MODEL_PLATFORM="rk3588"' rockchip-rknn-runtime rockchip-rkllm rockchip-rga-dev; do
            expect "$metadata" "$item"
        done
        expect "$metadata" 'RF_FEATURE_DESKTOP_MODE="gnome"'
        for item in telemetry-agent libopencv-dev ros-jazzy-ros-base docker.io rk-camio-full rkrobot-yolo rkrobot-llm \
                    gdm3 gnome-shell rockchip-rknn-lite2 python3-dronecan \
                    rkrobot-libcanard-dev ros-jazzy-rmw-zenoh-cpp libgstreamer1.0-dev; do
            expect "$metadata" "$item"
        done
    fi
    [[ $metadata != *telemetry-receiver* ]]
    ./build.sh plan "$product"
done
