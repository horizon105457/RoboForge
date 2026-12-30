# RK3588 kernel and Orange Pi CM5 BSP layers

For the local RK3576 YR7635 MAIN V20 layout and boot checks, see
[Y3](platform-architecture.md#y3). The CM5 UBOOT partition below is specific
to the two-file loader.

## Selection and ownership

`full` inherits `minimal`. The default [CM5 Base](../config/boards/orangepi-cm5-base.yml)
is the reference target for these two products. Each Wic targets a specific carrier.
Boards resolve from `config/boards/<board>.yml`. Use `extends` to inherit
targets and hardware defaults. The selected kas file includes its parent
and selects any additional repositories and layers. A machine can use
`require` to reuse SoC and board configuration, while a layer can supply
machine overrides, recipes and `.bbappend` files at any level.

The [MiniCore board](../config/boards/orangepi-cm5-minicore-v2.yml) and Base inherit
[the same CM5 settings](../config/boards/include/orangepi-cm5.yml) independently. Its [kas file](../kas/minicore.yml) adds a pinned private
layer under `layers/meta-minicore`. The machine requires the CM5 include.
A DTB append adds the selected DTS and Kbuild via `FILESEXTRAPATHS`,
`SRC_URI` and `RF_DTS_FILES`. The common recipe retains the CM5 core DTSIs.
[Prepare the private checkout](cloud-sources.md#optional-bsp-layer) first.

To build for MiniCore, put this example in `config/recipes/local-mini.yml`.

```yaml
extends: [../products/minimal.yml]
board: orangepi-cm5-minicore-v2
```

Change the parent to full as needed. MiniCore defaults to the I2C5
IMU. Use `hardware: {imu: false}` for UART1. Base rejects this hardware option.
MiniCore pairs the CSI plugin with OV13855 IQ data. Use `./build.sh show local-mini`
and `./build.sh plan local-mini` before building. Existing inherited overlays
also need the explicit board setting. The selected board affects the root PARTUUID.

| Input | Owned by | Reuse |
| --- | --- | --- |
| `linux-image-6.12.69-rf-rk3588-rt` | [RK3588 family](../layers/meta-roboforge-rockchip/conf/machine/include/rk3588-family.inc) | Same source, configuration and module directory for both carriers |
| Boot policy and console | [CM5](../layers/meta-roboforge-rockchip/conf/machine/include/orangepi-cm5.inc) | Common U-Boot defconfig, SD before eMMC, carrier-specific autoboot defaults |
| Core module | [CM5 DTSIs](../layers/meta-roboforge-rockchip/recipes-kernel/linux/files/cm5-core) | PMIC, eMMC, CPU, GPU, NPU and media |
| [CM5 Base](../layers/meta-roboforge-rockchip/recipes-kernel/linux/files/cm5-base) | Local reference DTS and Kbuild | GMAC1, PCIe, USB, SD and HDMI |
| [MiniCore](../kas/minicore.yml) | Private machine, DTB append, IMU rules and IQ recipe | Power, CAM1, CAN, USB, SD and pin mux |

A family kernel does not imply every RK3588 board boots this image.
The build produces one static DTB. A carrier change requires a matching
boot configuration. Neither runtime overlay management nor board detection
is involved. The kernel supplies drivers. DT nodes describe connected hardware.
The reference board follows the pinned Orange Pi OP6.1 GMAC1 reset and delay
settings. Mainline uses a different reset GPIO and PHY mode. Check the
actual carrier revision, PHY link, both PCIe links, SD and USB power on hardware.
Wi-Fi and fallback AP operation require a suitable adapter and firmware.
The common RK3588 kernel supports r8152 and rtw88_8821cu USB adapters.
The two fixed RTL8152 ports and RTL8821CU radio are MiniCore equipment.
Only the MiniCore layer matches the two USB paths for persistent MAC policy
and retained interface names. CM5 Base may use optional USB adapters.
Verify port identity after a cold boot and check the Wi-Fi firmware load on hardware.

## U-Boot autoboot policy

Both shared products inherit the carrier default. To override it in a local
recipe, use `uboot: {policy: debug}`. Only these three literal names are
accepted. Replace any previous `uboot.bootdelay` field.

| Policy | Autoboot | Default boot targets | Bootflow |
| --- | --- | --- | --- |
| standard (CM5 Base) | 0, check pending input | mmc1 mmc0 nvme scsi usb | scan -bG |
| unattended (MiniCore V2 and CM5 robot fixtures) | -2, skip abort check | mmc1 mmc0 | scan -bG |
| debug | 1 second, allow interruption | mmc1 mmc0 nvme scsi usb pxe dhcp spi | scan -lb |

The two normal modes skip global methods such as the EFI boot manager.
Debug retains them and lists candidates while attempting to boot. On CM5
mmc1 is TF and mmc0 is eMMC. These are U-Boot defaults, independent of
BootROM and SPL selection. All modes retain serial output and the single
Extlinux entry. Skipping the abort check does not lock the console after
boot failure. Verify physical recovery and the selected media on the board.

The [CM5 Base development fixture](../tests/fixtures/recipes/cm5-robot.yml) and
[CM5 runtime example](ros2-modules.md) use unattended boot. The separate
YR7635 bring-up machine fixes its command to `bootflow scan -bG mmc0`
and sets `bootdelay=-2`. Omit the CM5 policy override there. See [Y4](platform-architecture.md#y4).

Inspect `RF_UBOOT_POLICY`, `RF_BOOTDELAY`, `RF_BOOT_TARGETS` and
`RF_BOOTFLOW_FLAGS` with `./build.sh show local-mini u-boot-rockchip`.
The loader deb version includes the policy. Use the matching loader for
Wic assembly and verification. An OS package upgrade alone does not replace
the on-disk loader. A saved environment or control DT can change runtime
values.

## Source inputs

The reference platform uses the three pinned Linux, U-Boot and rkbin sources.
Only MiniCore requires the [private BSP layer](cloud-sources.md#optional-bsp-layer). Product modules
have their own source and redistribution requirements.

| Git path | Required ref | Recipe |
| --- | --- | --- |
| [horizon105457/bsp-orangepi-cm5](https://github.com/horizon105457/bsp-orangepi-cm5) | `codex/cm5-v2` at `b172274338f8` | MiniCore BSP layer |
| [horizon105457/kernel](https://github.com/horizon105457/kernel) | `develop-6.12-rkrobot-core` | [Shared Linux source](../layers/meta-roboforge-rockchip/recipes-kernel/linux/rockchip-source.inc) |
| [horizon105457/u-boot](https://github.com/horizon105457/u-boot) | `rk35xx-cm5` | [u-boot-rockchip](../layers/meta-roboforge-rockchip/recipes-bsp/u-boot/u-boot-rockchip_2024.01.bb) |
| [rockchip-linux/rkbin](https://github.com/rockchip-linux/rkbin) | `master` | [rkbin-rk3588](../layers/meta-roboforge-rockchip/recipes-bsp/rkbin/rkbin-rk3588_1.0.bb) |

The CM5 DDR v1.08 and BL31 v1.34 bytes remain unchanged. Upstream tracks
[DDR](https://github.com/rockchip-linux/rkbin/commit/f7f31661c5743f85379e45da76913a0563a73597) and
[BL31](https://github.com/rockchip-linux/rkbin/commit/b95a8e92903079e7ddf1ef43e4bac22d73c2d20a)
in separate commits in the history used for RK3576. Preserve full Git history
in offline mirrors. The recipe checks both files against the previous
SHA-256 values. Where enabled, delivery provenance records the checkout
(`rkbin`) and both input commits (`rkbin_ddr`, `rkbin_bl31`).
Use the [paired release notes](https://github.com/rockchip-linux/rkbin/blob/3e288fe814e059dd06833495f845cab04ac20a5c/doc/release/RK3588_EN.md)
and separate board tests for any future binary upgrade.

Standard and RT share one Linux revision and driver series. The [common include](../layers/meta-roboforge-rockchip/conf/machine/include/rockchip-common.inc)
pins Linux and the RKBin checkout. The [RK3588 family include](../layers/meta-roboforge-rockchip/conf/machine/include/rk3588-family.inc)
pins U-Boot and the two CM5 firmware revisions. See the [ARM64 validation scope](platform-architecture.md). The Linux
recipe has no carrier fetch. The CM5 boot patch extends the native defconfig
and SPL boot order. The [DTB recipe](../layers/meta-roboforge-rockchip/recipes-kernel/linux/linux-dtb-rockchip_6.12.69.bb)
combines the common files with only the selected carrier. The imager uses
the U-Boot package, while the target installs the kernel and DTB.

The default kernel and DTB fetches share one bare Git cache. On first use
the fetcher requests just the selected branch at depth 1 over HTTP/1.1.
If the branch has advanced, it tries depths 64 and 1024. BitBake still
checks that the locked commit belongs to the branch. A missing pin stops
the build. Check the branch history before changing a revision. If the
commit is older than the depth limit, use a full mirror via `RF_LINUX_URI`.
Site overrides retain the standard BitBake Git command.

The product schema does not accept raw kas headers. Maintain site-specific
mirror changes in a private layer and keep the pinned revisions intact.
Advance the kas commit in `kas/minicore.yml` for a private BSP update. Increment the relevant
package revision for every published change. Kernel and DTB recipes use
the same vendor revision. Recheck binding headers and Kbuild interfaces
when changing this revision.

The firmware recipe pins a commit on `master` and verifies both input digests. Keep credentials out of
URIs. A source change requires a matching package revision, including changes
to patches, config fragments and device trees. See [source notices](../layers/meta-roboforge-rockchip/NOTICE.md).

## Build and inspect

Run through the workspace launcher on a trusted [builder](../README.md).
Prepare managed inputs before querying. Run each command separately.

```sh
./build.sh prepare minimal
./build.sh show minimal
./build.sh show minimal linux-rockchip
./build.sh plan minimal
./build.sh build minimal u-boot-rockchip
./build.sh build minimal linux-rockchip-meta
```

Native packages are in `build/tmp/deploy/isar-deb/ubuntu-noble-arm64/`.
The U-Boot package contains `idbloader.img` and `u-boot.itb` under
`/usr/lib/u-boot/<machine>/`. The Linux package supplies
the versioned ARM64 Image, configuration and modules. The DTB package owns
`/usr/lib/linux-image-<release>/rockchip/<variant>/<board>.dtb` for Isar export.
The DTB build uses the pinned Linux Git objects, vendor DTSIs, bindings and
Kbuild scripts with native compiler tools in the Debian builder. It can run
before a kernel build.

## Minimal package checks

Use a trusted minimal deploy tree containing all the listed packages, e.g.
immediately after an approved minimal image build. Each new package build
replaces the previous work tree, including its APT index.

```sh
deploy=build/tmp/deploy
packages=$deploy/isar-deb/ubuntu-noble-arm64
RF_MINIMAL_DEPLOY="$deploy" \
RF_NETWORK_DEB="$packages/nm-network-access/nm-network-access_0.2.0_all.deb" \
RF_PROXY_DEB="$packages/proxy-manager/proxy-manager_0.2.0_all.deb" ./build.sh test
```

The [offline checks](../tests/test_minimal_delivery.py) compare nine deployed
debs with the ARM64 APT pool and index, including the rkbin build dependency.
They check the kernel and module index, boot partition size limits for loader
files, DTB copies, Base model and device nodes, systemd units and the platform configuration.
The firmware and loader inputs are separate from target rootfs packages.

The native kernel tests check the ARM64 Image header, serial autoboot delay,
versioned dependencies and board settings. Test upgrades on disposable media.

## Minimal Wic check

For a newly built and identified CM5 Base Wic, use the matching U-Boot deb.
Omit --network for static verification. The network check runs the trusted image's Netplan generator under QEMU.

```sh
deploy=build/tmp/deploy
board=orangepi-cm5-base
./build.sh verify "$deploy/images/$board/roboforge-rootfs-ubuntu-noble-$board.wic" \
    --uboot-deb "$deploy/isar-deb/ubuntu-noble-arm64/u-boot-rockchip/u-boot-${board}_2024.01+rfr6+standard_arm64.deb" \
    --product minimal --mdns robot --ssh-password --network
```

## SD/MMC layout

Use the [minimal recipe](../config/products/minimal.yml) for the
[split layout](../layers/meta-roboforge-rockchip/wic/rockchip-sdmmc.wks.in).
The loader and FIT keep their offsets. Partition 2 is a 256 MiB journaled
ext4 BOOT at 16 MiB, mounted at /boot. Partition 3 starts at 272 MiB.
Only BOOT is marked legacy_boot. Both filesystems are mounted by UUID.
The kernel receives the product's root PARTUUID. Cloning copies all IDs.
Do not attach two copies with colliding IDs.

The DTB package now owns a second copy at
`/boot/dtb/<release>/rockchip/<variant>/<board>.dtb`.
Keep BOOT mounted during package operations. Downgrading a split system
to a DTB package that only installs under /usr/lib breaks the boot menu.
Moving an installed system between layouts requires a separate migration.

### Kernel and DTB maintenance

The [board metapackage](../layers/meta-roboforge-rockchip/recipes-kernel/linux/linux-rockchip-meta.bb)
selects a concrete kernel, carrier-specific DTB, initramfs-tools and Ubuntu
u-boot-menu. Each kernel requires a DTB provider for its release. Different
releases can coexist. A revision with an unchanged release replaces files
in place. For an ABI change, give the kernel a distinct release and package
name. Keep RF_KERNEL_VERSION, the kernel and DTB recipe versions and actual
kernelrelease in sync. Increment the metapackage version for a new dependency
set. Headers and debug symbols remain optional.

Isar decompresses the ARM64 Image. The recipe installs it as vmlinuz-RELEASE
so Noble linux-version can enumerate it. After Isar generates initramfs, the
[image class](../layers/meta-roboforge-rockchip/classes-recipe/rockchip-extlinux.bbclass)
runs u-boot-update, checks the three files and strips the /boot prefix from
their menu paths for Wic split disks. Later kernel installation and removal
use Debian hooks with the real BOOT mounted. The [board defaults](../layers/meta-roboforge-rockchip/recipes-kernel/linux/files/50-board.conf.tmpl)
select the highest version with one label, prompt 0 and timeout 0.
The Noble 4.2.3ubuntu1 generator writes a menu title before prompt 0.
In the pinned U-Boot, a top-level menu directive sets prompt to 1, then
prompt 0 clears it. With timeout 0, menu_get_choice takes the default
without displaying an interactive selection. Keep this order when upgrading
the generator. The [autoboot policy](#u-boot-autoboot-policy) applies separately.
Product PARTUUID, console and isolation arguments live in
`/etc/u-boot-menu/conf.d/90-product.conf`. Run `sudo u-boot-update` after
editing that file. Direct edits to extlinux.conf are overwritten.

Use matching trusted local debs in a maintenance window. The build-time
Isar APT repository is removed from the target. For a DTB-only revision at
the same path the DTB deb alone suffices.

```sh
findmnt --mountpoint /boot
df -h /boot
uname -r
linux-version list --paths
sudo apt install ./candidate-dtb.deb ./candidate-kernel.deb ./candidate-meta.deb
sudo dpkg --audit
cat /boot/extlinux/extlinux.conf
```

Check all three paths relative to BOOT and verify the root PARTUUID before
rebooting. The next boot uses the highest installed release immediately.
An older installed release has no automatic fallback or trial state. Keep
recovery media and known-good debs available. To revert, boot maintenance
media if necessary and restore the matching package set, remove the unwanted
higher release and regenerate the menu. Never remove the running kernel.
The one-entry setting does not reclaim space on the 256 MiB BOOT. Review
package removals and available space before every update.

The [delivery](directories.md) includes the disk image, bmap, manifests,
SBOMs and matching boot files. Verify it with `./build.sh verify "$delivery/image.wic"`.
Minimal uses a public development password, a build login key and first-boot SSH host keys.
They automatically join the [public setup Wi-Fi](network-access.md) when available. Keep the [delivery credentials](identity.md) private.
Test boot, device firmware and recovery separately before deployment.
