# Historical ARM64 boot package regression

This M3.10 fixture uses the retired roboforge-boot CLI. It cannot verify the
current [native u-boot-menu integration](../../docs/rockchip.md#kernel-and-dtb-maintenance).

Run [init](init) as PID 1 in a disposable offline QEMU guest. It installs,
downgrades and removes packages, changes the boot menu and powers off the
guest. Use only scratch disk images. Keep host devices, networks, production
images and operator credentials out of the guest. Never publish test debs.

## Guest and inputs

Prepare a fresh merged-/usr Noble arm64 test root with dpkg, initramfs-tools,
busybox-initramfs, coreutils, diffutils, mount, util-linux, kmod, cpio,
compression tools and their dependencies. Include the normal maintainer
script helpers and mount points. Leave the boot menu absent. Preserve
/usr/share/initramfs-tools/init and install the test script as /init (0755).
Use the root PARTUUID below in /etc/fstab. Populate /fixtures as follows.

| File | Source |
| --- | --- |
| kernel.deb | Native CM5 v2 6.12 RT image, 6.12.69+rfr5 |
| boot.deb | Native I2C5 RT boot package, 1.0+rfr2 |
| dtb.deb | Native I2C5 6.12 DTB, 400 kHz, r4 |
| revision.deb | Repack kernel.deb with Version 6.12.69+rfr5.test1 |
| dtb2.deb | Same identity as dtb.deb with the test 100 kHz DTB and Version 6.12.69+rfr5.test1 |
| virt31.deb, virt155.deb | Two generic Ubuntu arm64 kernels in a test-only 6.8 slot |
| virt-dtb.deb | QEMU virt DTB in the 6.8 slot |

For each 6.8.0-N-generic release (N = 31 or 155), extract the control files
from kernel.deb with dpkg-deb -e. Use linux-image-rf-cm5-v2-6.8-rt and
Version 6.8.0-N.test1. Change the version variable in preinst, postinst,
prerm and postrm to the full generic release. The suffix exercises package
selection only. Both virtual kernels are generic. Put the uncompressed
Image (gzip -dc on the Noble vmlinuz), config and System.map in /boot using
the native package naming convention. Include modules.order, modules.builtin,
modules.builtin.modinfo, .fresh-install and kernel/fs/nls/nls_iso8859-1.ko.zst
under /lib/modules/RELEASE. Use the corresponding release's files.

Use the control files from dtb.deb with the 6.8 package suffix and
Version 6.8.0-31.test1. Generate a virt DTB with QEMU dumpdtb for the same
CPU, RAM, PCI disk and device configuration as the trial. Install it with
the CM5 basename under the 6.8 sibling of the native DTB directory.
Regenerate DEBIAN/md5sums for changed payloads and pack with
`dpkg-deb --root-owner-group -b`. Use a fresh filesystem for each test run.

## Two boots

Use a 913 MiB GPT image with an empty first partition at sectors 16384-32767,
then an 896 MiB ext4 root at sector 32768 (512-byte sectors, GPT attribute
bit 2, PARTUUID e675ccd6-f78e-50ca-a6db-bb961763f744). Populate the root
with guest ownership. For both boots use qemu-system-aarch64 with
`-cpu cortex-a72 -m 1500 -smp 4 -nodefaults -display none -serial stdio
-monitor none -nic none -no-reboot` and a raw virtio-blk-pci disk.

1. Boot `-machine virt` with the uncompressed 6.8.0-31-generic Image using
   `-kernel` and the following command line, without an initramfs.

   ```text
   console=ttyAMA0 panic=1 loglevel=4 root=PARTUUID=e675ccd6-f78e-50ca-a6db-bb961763f744 rw rootwait init=/init
   ```

   Expect PASS-dtb, PASS-same-release, PASS-removal, PASS-coexist and
   PASS-guest. Expected dpkg removal errors must identify the actual guard.
2. Clone the powered-off test disk. Boot the clone with `-machine virt,acpi=off`
   and `-bios u-boot.bin` from the product U-Boot revision (62664149) built
   for qemu_arm64_defconfig with CMD_SYSBOOT enabled and BOOTSTD_FULL off.
   Interrupt autoboot and use the console.

   ```text
   setenv fdt_addr_r 0x48000000
   virtio scan
   sysboot virtio 0:2 any ${pxefile_addr_r} /boot/extlinux/trial.conf
   ```

   Expect PASS-confirm-rollback and PASS-guest. Check for absence of
   FAIL-guest in both logs. Inspect the powered-off clone with e2fsck -fn
   on the extracted root partition. The default must be back to 6.12.
   This checks menu restoration. The RK3588S kernel requires separate
   hardware acceptance.
