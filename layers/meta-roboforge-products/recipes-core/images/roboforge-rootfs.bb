# SPDX-License-Identifier: GPL-3.0-or-later
DESCRIPTION = "RoboForge Ubuntu filesystem for ${MACHINE}"
DESCRIPTION:rootfs-arm64 = "RoboForge board-independent Ubuntu filesystem"
LICENSE = "GPL-3.0-or-later"
PV = "0.1"
SBOM_DISTRO_NAME = "RoboForge-Ubuntu-Noble"
SBOM_DISTRO_VERSION = "${PV}"
SBOM_DISTRO_SUMMARY = "${DESCRIPTION}"
SBOM_DISTRO_SUPPLIER = "RoboForge"
inherit image
ROOTFS_FEATURES:remove:rootfs-arm64 = "generate-initrd"
TAR_OPTIONS:append = " --xattrs --xattrs-include='*' --acls --numeric-owner"

# Do not misidentify the framework's Git tag as a RoboForge release.
ISAR_RELEASE_CMD = "git -C /work describe --always --dirty --tags || echo development"

# The bootstrap generates en_US. The default image uses glibc's C.UTF-8.
# Let APT purge the generator and its data in the existing install transaction.
ROOTFS_INSTALL_COMMAND_BEFORE_EXPORT:remove = "image_install_localepurge_download"
ROOTFS_INSTALL_COMMAND:remove = "image_install_localepurge_install"
ROOTFS_APT_ARGS:append = " --purge"
require session.inc

RF_HOSTNAME ?= "robot"
ROOTFS_POSTPROCESS_COMMAND:prepend = "roboforge_system_defaults "
roboforge_system_defaults() {
    if [ -n "${RF_USER}" ] && grep -q '^${RF_USER}:' '${ROOTFSDIR}/etc/passwd'; then
        bbfatal "Product account conflicts with an existing account"
    fi
    printf '%s\n' '${RF_HOSTNAME}' | run_privileged tee '${ROOTFSDIR}/etc/hostname' >/dev/null
    printf '%s\n' '127.0.0.1 localhost' '127.0.1.1 ${RF_HOSTNAME}' '::1 localhost ip6-localhost ip6-loopback' \
        | run_privileged tee '${ROOTFSDIR}/etc/hosts' >/dev/null
    printf '%s\n' 'APT::Install-Recommends "false";' \
        | run_privileged tee '${ROOTFSDIR}/etc/apt/apt.conf.d/90roboforge' >/dev/null
}

ROOTFS_POSTPROCESS_COMMAND:append = " roboforge_maintenance_defaults"
roboforge_maintenance_defaults() {
    # No news, LVM snapshots or periodic APT policy. Maintenance is explicit.
    run_in_chroot '${ROOTFSDIR}' systemctl --no-reload disable \
        motd-news.timer e2scrub_all.timer e2scrub_reap.service \
        apt-daily.timer apt-daily-upgrade.timer
}
