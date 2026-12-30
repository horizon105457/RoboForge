#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
action=$1
config=$2
# An existing framework cache must match the pinned revision. Never update a
# developer checkout in response to a build command.
# A warm Isar cache says nothing about additional repositories. Reuse only
# after kas shell has checked out the whole selection in this invocation.
reuse=(--skip finish_setup_repos --skip repos_checkout --skip repos_apply_patches)
if [[ -e cache/isar ]]; then
    expected=$(python3 -c 'import yaml; print(yaml.safe_load(open("kas/base.yml"))["repos"]["isar"]["commit"])')
    [[ -d cache/isar/.git ]] || { echo 'Incomplete Isar checkout' >&2; exit 2; }
    actual=$(git -C cache/isar rev-parse --verify HEAD)
    changes=$(git -C cache/isar status --porcelain)
    [[ $actual == "$expected" && -z $changes ]] ||
        { echo 'Isar cache must be clean and match kas/base.yml' >&2; exit 2; }
fi
target=()
if [[ -n ${3:-} ]]; then target=(--target "$3"); fi
case $action in
    framework) exec kas checkout "$config" ;;
    modules)
        umask 077
        IFS= read -r token
        # An empty config keeps public requests anonymous without a second downloader.
        : > /run/rf/api
        if [[ $3 != local && -n $token ]]; then
            [[ $token =~ ^[A-Za-z0-9_]+$ ]] || { echo 'Invalid GitHub credential' >&2; exit 2; }
            printf 'machine github.com login x-access-token password %s\n' "$token" >/run/rf/.netrc
            printf 'header = "Authorization: Bearer %s"\n' "$token" >/run/rf/api
        fi
        unset token
        cat >/run/rf/request
        kas shell "${reuse[@]}" "$config" -c 'PYTHONPATH=/work:/work/cache/isar/bitbake/lib python3 -m scripts.modules --native' >&2
        cat /run/rf/result
        ;;
    parse) exec kas build "$config" -- -p ;;
    show)
        kas build "${target[@]}" "$config" -- -e 2>&1 |
            awk '
                /(WARNING|ERROR): .*RF_GIT_(URI|BRANCH|REV) (is|must) / {
                    if (!seen[substr($0, index($0, "RF_GIT_"))]++) print >> "/dev/stderr"
                }
                { sub(/^.* - INFO + - /, ""); print }
            ' |
            grep -E '^(WORKDIR|PN|BPN|PV|RF_MODULE_INPUTS|RF_RELEASE_REPO|RF_RELEASE_SHA256|DESCRIPTION|LICENSE|DEPENDS|DEBIAN_DEPENDS|DEBIAN_PROVIDES|DEBIAN_SOURCE|DPKG_ARCH|PACKAGE_ARCH|BUILD_ARCH|ISAR_CROSS_COMPILE|DEB_BUILD_PROFILES|DEB_BUILD_OPTIONS|DISTRO|DISTRO_APT_SOURCES|DISTRO_APT_PREFERENCES|DISTRO_ARCH|BBFILE_COLLECTIONS|BB_STRICT_CHECKSUM|KERNEL_IMAGE_PKG|MACHINE|MACHINEOVERRIDES|KERNEL_NAME|KERNEL_NAME_PROVIDED|KERNEL_DEBIAN_DEPENDS|LINUX_VERSION_EXTENSION|KERNEL_DEFCONFIG|WKS_FILE|WKS_TEMPLATE_PATH|IMAGE_BOOT_FILES|IMAGER_INSTALL|IMAGER_BUILD_DEPS|ROOTFS_FEATURES|DTB_FILES|U_BOOT_CONFIG|U_BOOT_BIN_INSTALL|SRCREV|SRCREV_FORMAT|RF_DTS_FILES|IMAGE_FULLNAME|IMAGE_FSTYPES|ROOTFS_PACKAGES|RF_(PRODUCT_BOARD|BOOT_PARAMETERS|UBOOT_POLICY|BOOTDELAY|BOOT_TARGETS|BOOTFLOW_FLAGS|BOOT_EXTRA|FEATURES|FEATURE_DESKTOP_MODE|FEATURE_ROS2_DISCOVERY|FEATURE_ROS2_FOXGLOVE|MDNS|WIFI|WIFI_POWERSAVE|NM_NETWORK_ACCESS|USER|SSH_CLIENT_ALIAS|SSH_LOGIN_MODE|SSH_HOST_MODE|SSH_PASSWORD|TIME_SYNC|SUDO|LOGIN_GROUPS|HOME_MODELS|INFERENCE_CONFIG_APPS|LINGER|AUTOLOGIN_CONSOLE|AUTOLOGIN_SERIAL|AUTOLOGIN_DESKTOP|RMW|FEATURE_DOCKER_AUTOSTART|LOCALE|TIMEZONE|NETWORK|SSH|EXPAND_ROOT|LOCAL_CONSOLE|SPLIT_BOOT|HOSTNAME|DTB_PACKAGE|DTB_ROOT|BSP_VARIANT|ROOT_PARTUUID|SOC|SOC_FAMILY|SOM|ISP|NPU_STACK|NPU_CORES|GPU_DRIVER|MODEL_PLATFORM|KERNEL_PROFILE|KERNEL_SERIES|BOARD_UART1_MUX|MODULE_FILE|GIT_BRANCH|GIT_REV)|ROOTFS_APT_ARGS|DEPLOY_DIR_IMAGE)=' ||
            { echo "Metadata query failed. Run ./build.sh parse for diagnostics." >&2; exit 1; }
        ;;
    plan) exec kas build "${target[@]}" "$config" -- -n ;;
    finish)
        # Never use a pending export to rebuild inputs or generate another Wic.
        kas build "$config" -- -n 2>&1 | awk '
            /Running (noexec )?task [0-9]+ of/ {
                print
                if ($0 !~ /\/roboforge-rootfs[.]bb:do_(image|deploy|build)[)]$/) unsafe=1
                if ($0 ~ /:do_deploy[)]$/) deploy=1
            }
            /Tasks Summary:|ERROR:/ {print}
            END {if (unsafe || !deploy) {print "Refusing to rebuild during finish"; exit 1}}'
        exec kas build "${reuse[@]}" "$config" ;;
    build)
        kas shell "$config" -c '/work/cache/isar/scripts/isar-check-rootless -v'
        exec kas build "${reuse[@]}" "${target[@]}" "$config" ;;
    *) exit 2 ;;
esac
