# SPDX-License-Identifier: GPL-3.0-or-later
RF_BOOT_EXTRA ??= ""
KERNEL_IMAGE_PKG = "${RF_KERNEL_META}"
RF_BOOT_PARAMETERS = "rootwait rw ${@'console=tty0 ' if d.getVar('RF_LOCAL_CONSOLE') == '1' else ''}console=${MACHINE_SERIAL},${BAUDRATE_TTY}n8${RF_BOOT_EXTRA}"

# Run after Isar's deferred initramfs generation. Wic splits /boot out later.
ROOTFS_INSTALL_COMMAND:append = " rockchip_init_extlinux"
rockchip_init_extlinux() {
    run_in_chroot '${ROOTFSDIR}' sh -ec '
        product=/etc/u-boot-menu/conf.d/90-product.conf
        menu=/boot/extlinux/extlinux.conf
        mkdir -p /etc/u-boot-menu/conf.d
        printf "%s\n" "U_BOOT_ROOT=root=PARTUUID=${RF_ROOT_PARTUUID}" \
            "U_BOOT_PARAMETERS=\"${RF_BOOT_PARAMETERS}\"" "U_BOOT_FDT_DIR=/boot/dtb/" > "$product"
        /usr/sbin/u-boot-update
        for entry in "linux /boot/vmlinuz-${KERNEL_NAME}" "initrd /boot/initrd.img-${KERNEL_NAME}" "fdt /boot/dtb/${KERNEL_NAME}/${DTB_FILES}"; do
            grep -Fq "$entry" "$menu"
            test -s "${entry#* }"
        done
        if [ "${RF_SPLIT_BOOT}" = 1 ]; then
            # Restore the board default for future updates on mounted BOOT.
            sed -i "/^U_BOOT_FDT_DIR=/d" "$product"
            sed -i -E "s#^([[:space:]]*(linux|initrd|fdt)[[:space:]]+)/boot/#\\1/#" "$menu"
        fi
    '
}
