# SPDX-License-Identifier: GPL-3.0-or-later
# Isar has removed the build-only feed and its lists by this point. Refresh
# the runtime sources even when do_rootfs_install came from shared state.
do_rf_apt_indexes[network] = "${TASK_USE_NETWORK_AND_SUDO}"
do_rf_apt_indexes() {
    run_privileged_heredoc <<'EOF'
        set -e
        root="${ROOTFSDIR}"
        ${@insert_isar_mounts(d, '$root', '')}
        # Keep the target resolver (often a relative symlink) intact.
        resolver="$root/etc/resolv.conf"
        saved="$root/etc/resolv.conf.rf-save"
        if [ -e "$resolver" ] || [ -L "$resolver" ]; then
            mv -T "$resolver" "$saved"
            trap 'mv -Tf "$saved" "$resolver"' EXIT
        else
            trap 'rm -f "$resolver"' EXIT
        fi
        cp -L /etc/resolv.conf "$resolver"
        chroot "$root" /usr/bin/apt-get update \
            -o APT::Update::Error-Mode=any -o Acquire::Retries=2 \
            -o Acquire::Languages=none -o Acquire::GzipIndexes=true \
            -o Acquire::IndexTargets::deb-src::Sources::DefaultEnabled=false \
            -o Dir::Cache::pkgcache= -o Dir::Cache::srcpkgcache=
EOF
}
addtask rf_apt_indexes after do_rootfs_install before do_rootfs_finalize
