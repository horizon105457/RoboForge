# Legacy FAT regression

This fixture requires the original FAT-era packages. Current eMMC builds use
[the ext4 regression](../boot-upgrade/README.md).

Run [init](init) as PID 1 in a disposable ARM64 VM. The test fills a scratch
FAT filesystem, changes its mount state and shuts the guest down. Use an
empty disk image and no device passthrough. The guest never needs a network.

## Inputs

Use a fresh Noble ARM64 initramfs tree with an empty dpkg database, merged
/usr, dash, coreutils, diffutils, grep, mawk, tar, mount, util-linux, dpkg,
APT, kmod and their libraries. Include the usual mount points, /etc/passwd,
/etc/group, /var/lib/dpkg/status, /var/log and APT cache directories.
Use an uncompressed ARM64 Image with PL011, virtio-blk, devtmpfs, FAT,
codepage 437 and SysRq support. If ISO 8859-1 is modular, put the matching
uncompressed nls_iso8859-1.ko at /nls.ko in the guest.

Supply the following files in the guest's /fixtures directory. Use the
native package outputs under
`build/tmp/deploy/isar-deb/ubuntu-noble-arm64/`.

| File | Input |
| --- | --- |
| A.deb | Selected I2C5 DTB package |
| B.deb | Same package name and path, higher Debian version and different DTB |
| sync.deb | Matching I2C5 extlinux companion from the eMMC product |
| uart.deb | UART1 DTB package from cm5 |
| A.dtb, B.dtb | Expected binary trees extracted independently from the corresponding debs |

Build the modified DTB in a local product with its own BSP pin and a higher
recipe PR. Do not change the production pin. Check the two expected DTB
properties independently with fdtget. Record the versions and expected hashes with each test run.

## Run

From the repository root, set GUEST to the disposable tree and IMAGE to
the uncompressed guest kernel. Use Bash and a fresh scratch directory.
Only the generated boot.fat is attached as a disk.

```bash
set -euo pipefail
work=$(mktemp -d)
install -m 0755 tests/dtb-upgrade/init "$GUEST/init"
(cd "$GUEST" && find . -print0 | cpio -o -0 -H newc --owner 0:0) | gzip -1 > "$work/initrd.gz"
mkfs.fat -C -F 16 -n BOOT "$work/boot.fat" 262144
timeout 180 qemu-system-aarch64 -machine virt -cpu cortex-a72 -smp 2 -m 1024 \
    -nodefaults -display none -serial stdio -monitor none -nic none -no-reboot \
    -kernel "$IMAGE" -initrd "$work/initrd.gz" \
    -append 'console=ttyAMA0 panic=1 loglevel=4 rdinit=/init' \
    -drive "file=$work/boot.fat,format=raw,if=none,id=boot" \
    -device virtio-blk-device,drive=boot | tee "$work/guest.log"
grep -q '^PASS-guest' "$work/guest.log"
fsck.fat -n "$work/boot.fat"
mtype -i "$work/boot.fat" ::/rk3588s-orangepi-cm5-minicore.dtb | cmp - "$GUEST/fixtures/A.dtb"
```

The negative cases deliberately produce dpkg and APT errors. A successful
run ends with PASS-guest, a clean FAT check and a byte match with A.
