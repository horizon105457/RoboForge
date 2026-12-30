# RoboForge

[中文指南](docs/README.zh-CN.md) · [Status](docs/status.md) · [Decisions](docs/decisions.md) · [Contributing](CONTRIBUTING.md)

Build Ubuntu Noble ARM64 robotics systems with kas, Isar and BitBake. The CM5
products default to Orange Pi CM5 Base (RK3588S), with a Linux 6.12 RT
kernel and separate ext4 BOOT and ROOTFS partitions. Each builds a Wic
from declared sources. Inheritance never consumes an earlier image.

| Product | What it adds |
| --- | --- |
| [minimal](config/products/minimal.yml) | Bootable base, expansion, Ethernet, Wi-Fi, mDNS, SSH, sudo, [recovery AP](docs/network-access.md) and [proxy management](docs/proxy-manager.md) |
| [full](config/products/full.yml) | GNOME on Xorg, GPU acceleration, CPU isolation, ROS 2 Jazzy, DroneCAN, [local telemetry](docs/modules.md#telemetry-release), OpenCV, Python and C++ tools, Docker, CamIO, hardware media, NPU runtimes, YOLO and LLM tools without weights |

[Tested source b269c2a](docs/status.md) produced both CM5 images from empty
project caches. Both passed offline checks. The full run needed a separate
host export. Board testing is pending.

The experimental [full-yr7635](config/products/full-yr7635.yml) targets
YR7635 MAIN V20 (RK3576) with a [local BSP](docs/platform-architecture.md#full).
It shares the [development environment](config/overlays/full-common.yml)
including GNOME, ROS 2, Docker and software media. It uses shared CPUs with
PREEMPT_RT. Both full images passed [local offline checks](docs/platform-architecture.md#full).
Board boot, display, physical networking and acceleration still need hardware tests.
Use `full-yr7635` during bring-up. [H1–H10](docs/full-hardware.md) tracks
the remaining hardware requirements for `full` on RK3576.

### Board selection

```sh
./build.sh show full --board RK3588s-opiCM5-base
./build.sh plan full --board RK3588s-opiCM5-minicoreV2
./build.sh show minimal --board RK3576-yr7635
```

`--board` replaces only the inherited board for one invocation. Repeat it
when resuming an overridden job. Lowercase spellings and existing MACHINE
names work too. The product name is the delivery label. For example, either
CM5 selection builds into `output/full-<UTC>/`. Check `RF_PRODUCT_BOARD`,
`MACHINE` and `DTB_FILES` before building. Preserve an existing `build/`
outside the workspace before switching boards. H1 changes the generated root
PARTUUID once. Renaming the same recipe now preserves that ID.

Keep device-specific recipes in Git-ignored `config/recipes/local-NAME.yml`.
They can extend a shared product and add their own applications.

Minimal is headless. CM5 `full` selects a [GNOME debugging desktop](docs/desktop.md)
and Panthor firmware. Both SoCs use [Mesa](docs/desktop.md#gpu). The
`RF_GPU_DRIVER` value in `show` identifies the kernel driver. Check
`RF_FEATURES` for GPU selection. The local YR7635 BSP enables Panfrost bring-up. Rendering remains unverified.

Review and accept the [Arm terms](layers/meta-roboforge-rockchip/NOTICE.md) and
[RKNN SDK license](https://github.com/airockchip/rknn-toolkit2/blob/v2.5.0/LICENSE) before fetching full inputs.
Full also uses RKAIQ for CSI. Confirm permission to use the
[restricted headers and runtime](docs/distribution-boundary.md#rkaiq-6330)
before building. Public access to the vendor package does not establish
permission to redistribute the CSI plugin or the image.

All three recipes use UTC and C.UTF-8. Select a language,
time zone and login credentials in the device recipe.
The shared products use anonymous Git and release downloads. See
[build inputs](docs/cloud-sources.md) for the pinned dependencies and
[distribution boundaries](docs/distribution-boundary.md) before sharing artifacts.
The [validation status](docs/status.md) distinguishes local checks from public builds.

Select a [carrier](docs/rockchip.md#selection-and-ownership) before building.
Existing site recipes inheriting a product also inherit the new CM5 Base default.
For MiniCore, [prepare the optional BSP layer](docs/cloud-sources.md#optional-bsp-layer)
and set `board: RK3588s-opiCM5-minicoreV2` in a site recipe.
Do not cross-flash carrier images. Board testing is pending.

Both CM5 products fetch DDR and BL31 firmware. Review and accept the
[Rockchip binary terms](https://github.com/rockchip-linux/rkbin/blob/3e288fe814e059dd06833495f845cab04ac20a5c/LICENSE) before building.
Keep the parent directory private. The checkout itself must be traversable
by the rootless builder. A checkout created under umask 077 can fail this check.

## Build prerequisites

On Linux with Bash, Python 3.10+ and PyYAML, run the offline host tests.
Some tests require OpenSSH or prebuilt, trusted debs. The native
commands require Docker, flock, network access and a trusted checkout owned
by a non-root user. Use a path without colons. The launcher pins the builder
by digest and [Isar by commit](kas/base.yml).

For headless ROS 2 control, see [robot-runtime](docs/ros2-modules.md).

### Build the shared images

Review the firmware terms above before building. Use a
trusted host and an isolated network. The development login is
`robot` / `robot` with passwordless sudo. Build fetches missing inputs.
GitHub anonymous rate limits apply. No GitHub CLI login is required by either default configuration.

```sh
git clone https://github.com/horizon105457/RoboForge.git
cd RoboForge
./build.sh build minimal
```

Check [source access](docs/cloud-sources.md#full-build-prerequisites)
and the additional licenses first. To build both products from one upstream
clone, create a second checkout locally from the same committed revision.
This excludes uncommitted changes and keeps build directories independent.

```sh
git clone --no-hardlinks . ../RoboForge-full
cd ../RoboForge-full
./build.sh build full
```

For full alone, run the last command directly in a fresh checkout.
Each checkout writes its own `output/` directory. To inspect a product
without compiling it, run these optional checks in its checkout.

```sh
./build.sh test
./build.sh prepare minimal
./build.sh show minimal
./build.sh plan minimal
```

Run one native command at a time. A plan checks the task graph. It can
populate framework caches but does not compile packages or fetch every input.
For optional compatibility checks, prepare the recipe fixtures used by
`bash tests/native.sh`, e.g. `./build.sh fixture prepare telemetry`.
The kas-only fixtures such as `base` support show and plan only.
Fixtures cannot build images.

## Managed modules

[Module registry](config/modules.yml) entries are enabled by products.
Run `./build.sh prepare full` to fill missing managed inputs. Use
`./build.sh prepare full --refresh --check` to preview upstream choices or
`./build.sh prepare full --refresh dronecan-tool` to refresh one module. The shared products select one channel per component.
Release debs are pinned by version and SHA-256. Hardware modules use
fixed Git commits. Refresh cannot change these pins.
Builds reuse a local release or source and fetch missing managed inputs.
Use `./build.sh build full --offline` to forbid managed downloads. This option
does not cover kas, APT or third-party sources. Queries (`show`, `plan`,
`parse`) require local managed inputs. See `delivery.json` for the selected
modules and the image manifest for installed packages.
See [release updates](docs/modules.md#release-updates).

## Prepare one device

**Shared development images use the public login `robot` / `robot` over SSH and locally.**
The account has passwordless sudo. Use an isolated network until an administrator
has taken ownership. Follow the [identity guide](docs/identity.md) for private builds.
Shared images automatically join a WPA2 hotspot named `RoboForge-Setup` with
the public passphrase `RoboForge123` at priority -100. A private
[network file](docs/network-access.md) replaces this example.
The device's recovery AP defaults to `RoboForge-robot` with the public password
`12345678`. Override `ap.auth.psk` in the site file before deployment.
For a single device with its own pre-registered SSH host fingerprint:

```sh
./build.sh init-local full rover1
./build.sh prepare local-rover1
./build.sh show local-rover1
./build.sh plan local-rover1
```

This creates a private overlay with a random initial password in `user.password`,
SSH access and recovery credentials. Add `--password` to choose the password interactively.
Shared builds generate the login key when assembling the root filesystem.
Each device generates its own host keys and machine ID on first boot.
Check the Ed25519 fingerprint on the console before trusting a new destination.
Password login stays enabled unless `ssh.password_authentication` is false.
`init-local` registers both pairs once for reuse across local builds.
Use `--board` to select another registered BSP. Follow `LOGIN.txt` beside
`image.wic` to connect from the delivery directory. Keep the entire delivery
private, including `private/id_ed25519`. A public-key-only registration
leaves the corresponding private key with its operator.
Add named networks to the generated private network.yaml. The preferred
`system.network.nm_network_access.config_file` installs it as 90-site.yaml.
Native keyfiles remain optional through `system.network.networkmanager.profiles`.
Do not clone a personalized image. New local recipes require a password for sudo
and omit Docker group membership. Shared profiles keep passwordless sudo
and full grants Docker access. Review these development
permissions before deployment. See [migration and device checks](docs/cm5-acceptance.md).

## Build

Prepare [cloud sources](docs/cloud-sources.md) on a dedicated Linux builder.
The [launcher](build.sh) mounts this workspace writable. For build and finish, rootless Isar uses SYS_ADMIN and unconfined seccomp, AppArmor and
system paths in the container. Use only trusted metadata. Keep personal
keys outside the workspace. Protect the build tree and all disk deliveries.

```sh
./build.sh prepare minimal
./build.sh build minimal nm-network-access   # verify and import the selected release deb
./build.sh build minimal proxy-manager       # import the selected proxy package
./build.sh prepare local-rover1              # optional prefetch
./build.sh build local-rover1                # complete disk
```

Prepare leaves `build/` intact. Builds reuse a managed
workspace for the same product. Use separate checkouts for different products or move the previous
build tree aside first. The shared download and task caches
live under `cache/`. Ubuntu archives are live.

If the disk monitor stops a job after `do_image_wic` succeeds, keep the
workspace and restore sufficient space. Run `./build.sh finish PRODUCT` for
the same job. It checks the product and rejects a dry run that requires
rebuilding the disk or its inputs. If native metadata already exists, finish retries only the host export.

A successful whole disk build exports `output/<recipe>-YYYYMMDD-HHMMSS/`
in UTC. The host needs GNU cp. From the delivery run `sha256sum -c SHA256SUMS`.
Ensure `sgdisk`, `debugfs`, `e2fsck`, `dumpe2fs`, `dpkg-deb`, `fdtget` and `lsinitramfs` are on PATH (often in `/usr/sbin`).
Set `delivery` to the new delivery directory. Run the matching check from the project root.

```sh
./build.sh verify "$delivery/image.wic" --product minimal         # minimal
./build.sh verify "$delivery/image.wic" --product full            # CM5 Base
./build.sh verify "$delivery/image.wic" --product full-yr7635    # YR7635 MAIN V20
```

Builders cannot consume previous deliveries. Keep the delivery private.

Each operator gets private `~/apps`, `~/dev`, `~/data`, `~/.config` and
`~/.local/bin`. NPU profiles also provide `~/models`. See the
[workspace, delivery and device layout](docs/directories.md).

[Modules](docs/modules.md) · [Boot and updates](docs/rockchip.md) ·
[Real time](docs/cm5-realtime.md) · [Camera](docs/camera.md) · [Inference](docs/inference.md)

RoboForge original code and documentation use [GPL-3.0-or-later](LICENSE).
Third-party sources retain their respective licenses and notices.
