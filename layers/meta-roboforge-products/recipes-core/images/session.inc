# SPDX-License-Identifier: GPL-3.0-or-later
# Account flags are consumed by Isar's image-account-extension.
RF_USER ??= ""
RF_USER_GROUPS ??= ""
RF_ACCESS_GROUPS ??= ""
RF_DEVICE_GROUPS ??= ""
RF_DEVICE_ACCESS ??= "0"
RF_GROUP_LIST = "${RF_USER_GROUPS} ${RF_ACCESS_GROUPS} ${@d.getVar('RF_DEVICE_GROUPS') if d.getVar('RF_DEVICE_ACCESS') == '1' else ''}"
RF_LOGIN_GROUPS = "${@' '.join(dict.fromkeys(d.getVar('RF_GROUP_LIST').split()))}"
RF_AUTOLOGIN_CONSOLE ??= "0"
RF_AUTOLOGIN_DESKTOP ??= "0"
RF_AUTOLOGIN_SERIAL ??= "0"
RF_LINGER ??= "0"
RF_HOME_MODELS = "${@bb.utils.contains('RF_FEATURES', 'npu', '1', '0', d)}"
RF_SUDO ??= "disabled"
RF_PASSWORD_FILE ??= ""
RF_PASSWORD_RECIPE ??= ""
RF_AUTHORIZED_KEYS ??= ""
RF_LOCALE ??= "C.UTF-8"
RF_TIMEZONE ??= "UTC"
RF_NETWORK ??= "0"
RF_WIFI ??= "0"
RF_WIFI_POWERSAVE ??= ""
RF_NETWORK_PROFILES ??= ""
RF_NM_NETWORK_ACCESS ??= "0"
RF_NM_NETWORK_ACCESS_RECOVERY ??= ""
RF_NM_NETWORK_ACCESS_CONFIG ??= ""
RF_TELEMETRY_CONFIG ??= ""
RF_PROXY_CONFIG ??= ""
RF_CAMIO_CONFIG ??= ""
RF_CAMIO_GENERIC_CONFIG ??= ""
RF_CAMIO_RIG ??= ""
RF_FEATURE_ROS2_DISCOVERY ??= "subnet"
RF_FEATURE_ROS2_FOXGLOVE_BIND ??= "disabled"
RF_HOST_KEY ??= ""
RF_LOGIN_KEY ??= ""
RF_SSH_LOGIN_MODE ??= "disabled"
RF_SSH_HOST_MODE ??= "disabled"
# Regenerate only on a real rootfs task. Export retries reuse this task's keys.
RF_ACCESS_DIR = "${WORKDIR}/rf-identity/access"
do_rootfs_install[cleandirs] += "${WORKDIR}/rf-identity"
RF_CALIBRATION_FILES ??= ""
RF_SITE_FILES = "${RF_CALIBRATION_FILES} ${RF_NETWORK_PROFILES} ${RF_AUTHORIZED_KEYS} ${RF_PASSWORD_FILE} ${RF_PASSWORD_RECIPE} ${RF_NM_NETWORK_ACCESS_CONFIG} ${@' '.join(p + ' ' + p + '.pub' for p in (d.getVar('RF_HOST_KEY'), d.getVar('RF_LOGIN_KEY')) if p)}"
RF_SITE_FILES:append = " ${RF_NM_NETWORK_ACCESS_RECOVERY} ${RF_TELEMETRY_CONFIG} ${RF_PROXY_CONFIG}"
RF_SITE_FILES:append = " ${RF_CAMIO_CONFIG} ${RF_CAMIO_GENERIC_CONFIG}"
RF_MDNS ??= "0"
RF_TIME_SYNC ??= "0"
RF_SSH ??= "0"
RF_SSH_PASSWORD ??= "0"
RF_EXPAND_ROOT ??= "0"
RF_FEATURE_DESKTOP_MODE ??= "none"
RF_FEATURE_DOCKER_AUTOSTART ??= ""
RF_RMW ??= ""
RF_SERIAL_TTY = "${@d.getVar('MACHINE_SERIAL') if d.getVar('RF_AUTOLOGIN_SERIAL') == '1' else ''}"

USERS:append = " ${RF_USER}"
image_postprocess_accounts[vardeps] += "RF_USER RF_LOGIN_GROUPS"
python () {
    if d.getVar("RF_FEATURE_DESKTOP_MODE") == "cli" and "1" in (
            d.getVar("RF_FEATURE_DESKTOP_AUDIO"), d.getVar("RF_FEATURE_DESKTOP_BROWSER")):
        bb.fatal("Desktop audio and browser require a graphical session")
    if d.getVar("RF_AUTOLOGIN_SERIAL") == "1" and not d.getVar("MACHINE_SERIAL"):
        bb.fatal("Serial autologin requires a board serial console")
    name = d.getVar("RF_USER")
    if name:
        d.setVarFlag("USER_" + name, "flags", "create-home")
        d.setVarFlag("USER_" + name, "shell", "/bin/bash")
        d.setVarFlag("USER_" + name, "groups", d.getVar("RF_LOGIN_GROUPS"))
    if d.getVar("RF_SSH") == "1" or d.getVar("RF_SITE_FILES").split():
        # Don't export personalized root filesystems to shared state.
        d.setVar("SSTATE_SKIP_CREATION", "1")
}

IMAGE_PREINSTALL:append = "${@' network-manager netplan.io usbutils' if d.getVar('RF_NETWORK') == '1' else ''}"
IMAGE_PREINSTALL:append = "${@' wpasupplicant wireless-regdb iw nftables' if d.getVar('RF_WIFI') == '1' else ''}"
IMAGE_PREINSTALL:append = "${@' avahi-daemon libnss-mdns avahi-utils' if d.getVar('RF_MDNS') == '1' else ''}"
IMAGE_PREINSTALL:append = "${@' systemd-timesyncd' if d.getVar('RF_TIME_SYNC') == '1' else ''}"
IMAGE_PREINSTALL:append = "${@' nano less bash-completion' if d.getVar('RF_USER') else ''}"
IMAGE_PREINSTALL:append = "${@' sudo' if d.getVar('RF_SUDO') != 'disabled' else ''}"
IMAGE_INSTALL:append = "${@' sshd-regen-keys' if d.getVar('RF_SSH') == '1' else ''}"
IMAGE_INSTALL:append = "${@' expand-on-first-boot' if d.getVar('RF_EXPAND_ROOT') == '1' else ''}"
ROOTFS_PACKAGES:append = "${@' locales-' if d.getVar('RF_LOCALE') == 'C.UTF-8' else ' locales'}"
IMAGE_PREINSTALL:append = "${@' language-pack-zh-hans' if d.getVar('RF_LOCALE') == 'zh_CN.UTF-8' else ''}"

SRC_URI += "file://configure-system file://configure-station file://set-login-password file://prepare-ssh"
do_rootfs_install[file-checksums] += "${@' '.join(p + ':True' for p in d.getVar('RF_SITE_FILES').split())}"
ROOTFS_POSTPROCESS_COMMAND:append = " roboforge_session"
roboforge_session() {
    run_privileged_heredoc <<'EOF'
        set -eu
        ${@insert_isar_mounts(d, d.getVar('ROOTFSDIR'), '')}
        if [ -n "${RF_PASSWORD_RECIPE}" ]; then
            python3 '${WORKDIR}/set-login-password' '${RF_PASSWORD_RECIPE}' '${ROOTFSDIR}' '${RF_USER}'
        fi
        chroot '${ROOTFSDIR}' /usr/bin/env \
            models='${RF_HOME_MODELS}' mode='${RF_FEATURE_DESKTOP_MODE}' user='${RF_USER}' sudo='${RF_SUDO}' \
            console_login='${RF_AUTOLOGIN_CONSOLE}' desktop_login='${RF_AUTOLOGIN_DESKTOP}' \
            serial='${RF_SERIAL_TTY}' linger='${RF_LINGER}' \
            network='${RF_NETWORK}' nm_access='${RF_NM_NETWORK_ACCESS}' mdns='${RF_MDNS}' time_sync='${RF_TIME_SYNC}' \
            wifi_powersave='${RF_WIFI_POWERSAVE}' \
            ssh='${RF_SSH}' host_mode='${RF_SSH_HOST_MODE}' ssh_password='${RF_SSH_PASSWORD}' \
            locale='${RF_LOCALE}' zone='${RF_TIMEZONE}' expand='${RF_EXPAND_ROOT}' \
            docker_start='${RF_FEATURE_DOCKER_AUTOSTART}' \
            /bin/sh -s < '${WORKDIR}/configure-system'
        if [ -n "${RF_RMW}${RF_CAMIO_CONFIG}${RF_CAMIO_GENERIC_CONFIG}" ]; then
            python3 '${WORKDIR}/configure-station' '${ROOTFSDIR}' '${RF_RMW}' \
                '${RF_FEATURE_ROS2_DISCOVERY}' '${RF_FEATURE_ROS2_FOXGLOVE_BIND}' \
                '${RF_CAMIO_CONFIG}' '${RF_CAMIO_RIG}' '${RF_CAMIO_GENERIC_CONFIG}'
        fi
EOF
    if [ -n "${RF_CALIBRATION_FILES}" ]; then
        run_privileged_heredoc <<'EOF'
            set -eu
            data='${ROOTFSDIR}/home/${RF_USER}/data'
            uid=$(stat -c %u "$data")
            gid=$(stat -c %g "$data")
            install -d -m0700 -o "$uid" -g "$gid" "$data/calibration"
            for file in ${RF_CALIBRATION_FILES}; do
                test -s "$file" && test ! -L "$file" || exit 1
                install -m0600 -o "$uid" -g "$gid" "$file" "$data/calibration/"
            done
EOF
    fi
    if [ "${RF_NM_NETWORK_ACCESS}" = 1 ]; then
        run_privileged install -Dm600 -o root -g root '${RF_NM_NETWORK_ACCESS_RECOVERY}' \
            '${ROOTFSDIR}/etc/nm-network-access/conf.d/50-recovery.yaml'
    fi
    if [ -n "${RF_NM_NETWORK_ACCESS_CONFIG}" ]; then
        run_privileged install -Dm600 -o root -g root '${RF_NM_NETWORK_ACCESS_CONFIG}' \
            '${ROOTFSDIR}/etc/nm-network-access/conf.d/90-site.yaml'
    fi
    if [ -n "${RF_TELEMETRY_CONFIG}" ]; then
        awk '/^TELEMETRY_HUB_URL=/ { count++; valid = /^TELEMETRY_HUB_URL=https?:\/\/[^[:space:]\/]+(\/[^[:space:]]*)?$/ }
            END { exit !(count == 1 && valid) }' '${RF_TELEMETRY_CONFIG}' || \
            bbfatal "Expected a telemetry HTTP(S) destination in the site override"
        run_privileged install -Dm600 -o root -g root '${RF_TELEMETRY_CONFIG}' \
            '${ROOTFSDIR}/etc/telemetry-agent/telemetry-agent.conf'
    fi
    if [ -n "${RF_PROXY_CONFIG}" ]; then
        run_privileged install -Dm644 -o root -g root '${RF_PROXY_CONFIG}' \
            '${ROOTFSDIR}/etc/proxy-manager/proxy-manager.conf'
        run_privileged chroot '${ROOTFSDIR}' /usr/bin/proxy-manager config check
    fi
    if [ "${RF_SSH}" = 1 ]; then
        access='${RF_ACCESS_DIR}'
        sh '${WORKDIR}/prepare-ssh' "$access" '${RF_LOGIN_KEY}' '${RF_HOST_KEY}' ${RF_AUTHORIZED_KEYS}
        if [ "${RF_SSH_HOST_MODE}" = provisioned ]; then
            run_privileged install -m600 -o root -g root "$access/host.key" '${ROOTFSDIR}/etc/ssh/ssh_host_ed25519_key'
            run_privileged install -m644 -o root -g root "$access/host.key.pub" '${ROOTFSDIR}/etc/ssh/ssh_host_ed25519_key.pub'
        fi
        run_privileged install -Dm644 -o root -g root "$access/authorized_keys" '${ROOTFSDIR}/etc/ssh/authorized_keys/${RF_USER}'
    fi
    for input in ${RF_NETWORK_PROFILES}; do
        run_privileged install -Dm600 -o root -g root "$input" \
            "${ROOTFSDIR}/etc/NetworkManager/system-connections/$(basename "$input")"
    done
    if [ -n "${RF_PASSWORD_FILE}" ]; then
        # Pass only an encrypted hash over stdin, never in metadata or argv.
        awk 'NR != 1 || !/^\$(6|y)\$[a-zA-Z0-9./=$]+$/ {exit 1} END {if (NR != 1) exit 1}' '${RF_PASSWORD_FILE}' \
            || bbfatal "Expected a single yescrypt or SHA-512 crypt hash"
        awk '{print "${RF_USER}:" $0}' '${RF_PASSWORD_FILE}' | run_privileged chroot '${ROOTFSDIR}' /usr/sbin/chpasswd -e
    fi
}

# Record the selected native artifacts for the host exporter. The builder
# cannot see output/. The metadata contains no SSH key material.
RF_SSH_CLIENT_ALIAS ??= ""
RF_PROVENANCE ??= "{}"
do_rootfs_install[vardeps] += "RF_PROVENANCE"
do_deploy[postfuncs] += "${@bb.utils.contains('IMAGE_FSTYPES', 'wic', 'roboforge_delivery', '', d)}"
python roboforge_delivery() {
    import hashlib
    import json
    import os
    info = {
        "machine": d.getVar("MACHINE"),
        "board": d.getVar("RF_PRODUCT_BOARD"),
        "root_partuuid": d.getVar("RF_ROOT_PARTUUID"),
        "requested_packages": sorted({p for p in d.getVar("ROOTFS_PACKAGES").split() if not p.endswith("-")}),
        "docker_autostart": d.getVar("RF_FEATURE_DOCKER_AUTOSTART") == "1",
        "soc_family": d.getVar("RF_SOC_FAMILY"),
        "soc": d.getVar("RF_SOC"),
        "som": d.getVar("RF_SOM"),
        "bsp_variant": d.getVar("RF_BSP_VARIANT"),
        "kernel_profile": d.getVar("RF_KERNEL_PROFILE"),
        "model_platform": d.getVar("RF_MODEL_PLATFORM"),
        "gpu_driver": d.getVar("RF_GPU_DRIVER") if "gpu" in (d.getVar("RF_FEATURES") or "").split() else None,
        "modules": json.loads(d.getVar("RF_MODULE_INPUTS") or "{}"),
        "image": d.getVar("IMAGE_FULLNAME"),
        "kernel": d.getVar("KERNEL_NAME"),
        "dtb": os.path.basename(d.getVar("DTB_FILES")),
        "boot_policy": d.getVar("RF_UBOOT_POLICY"),
        "account": d.getVar("RF_USER"),
        "desktop": d.getVar("RF_FEATURE_DESKTOP_MODE"),
        "sudo": d.getVar("RF_SUDO"),
        "docker_access": "docker" in d.getVar("RF_LOGIN_GROUPS").split(),
        "ssh_password": d.getVar("RF_SSH_PASSWORD") == "1",
        "models": d.getVar("RF_HOME_MODELS") == "1",
        "time_sync": d.getVar("RF_TIME_SYNC") == "1",
        "wifi_powersave": d.getVar("RF_WIFI_POWERSAVE"),
        "ros_discovery": d.getVar("RF_FEATURE_ROS2_DISCOVERY") if d.getVar("RF_RMW") else None,
        "foxglove": d.getVar("RF_FEATURE_ROS2_FOXGLOVE") == "1",
        "foxglove_service": d.getVar("RF_FEATURE_ROS2_FOXGLOVE_BIND") != "disabled",
    }
    origin = json.loads(d.getVar("RF_PROVENANCE"))
    if origin:
        origin.update(linux=d.getVar("RF_LINUX_REV"), uboot=d.getVar("RF_UBOOT_REV"),
                      rkbin=d.getVar("RF_RKBIN_REV"),
                      rkbin_ddr=d.getVar("RF_RKBIN_DDR_REV"),
                      rkbin_bl31=d.getVar("RF_RKBIN_BL31_REV"))
        info["provenance"] = origin
    if d.getVar("RF_CAMIO_GENERIC_CONFIG"):
        with open(d.getVar("RF_CAMIO_GENERIC_CONFIG"), "rb") as f:
            info["camera_config_sha256"] = hashlib.sha256(f.read()).hexdigest()
    if d.getVar("RF_CAMIO_CONFIG"):
        with open(d.getVar("RF_CAMIO_CONFIG"), "rb") as f:
            info["vio_config_sha256"] = hashlib.sha256(f.read()).hexdigest()
    for path in d.getVar("RF_CALIBRATION_FILES").split():
        with open(path, "rb") as f:
            info.setdefault("calibration", {})[os.path.basename(path)] = hashlib.sha256(f.read()).hexdigest()
    configs = {"telemetry-agent": d.getVar("RF_TELEMETRY_CONFIG"),
               "proxy-manager": d.getVar("RF_PROXY_CONFIG")}
    for entry in (d.getVar("RF_INFERENCE_CONFIGS") or "").split():
        package, path = entry.split("=", 1)
        configs[package] = path
    for package, path in configs.items():
        if path:
            with open(path, "rb") as f:
                info.setdefault("module_configs", {})[package] = hashlib.sha256(f.read()).hexdigest()
    alias = d.getVar("RF_SSH_CLIENT_ALIAS")
    if alias:
        info["ssh"] = {
            "alias": alias, "hostname": d.getVar("RF_HOSTNAME"),
            "login_mode": d.getVar("RF_SSH_LOGIN_MODE"),
            "host_mode": d.getVar("RF_SSH_HOST_MODE"),
        }
        access = d.getVar("RF_ACCESS_DIR")
        info["ssh"]["access"] = os.path.relpath(access, d.getVar("TOPDIR"))
        files = ["login.pub", "authorized_keys"]
        if info["ssh"]["host_mode"] == "provisioned":
            files.append("host.key.pub")
        info["ssh"]["checksums"] = {}
        for name in files:
            with open(os.path.join(access, name), "rb") as f:
                info["ssh"]["checksums"][name] = hashlib.sha256(f.read()).hexdigest()
    directory = d.getVar("DEPLOY_DIR_IMAGE")
    with open(os.path.join(directory, info["image"] + ".wic.bmap"), "rb") as f:
        info["bmap_sha256"] = hashlib.sha256(f.read()).hexdigest()
    path = os.path.join(directory, "roboforge.json")
    with open(path + ".pending", "w") as f:
        json.dump(info, f)
    os.replace(path + ".pending", path)
}
