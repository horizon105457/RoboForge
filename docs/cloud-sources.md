# ARM64 cloud build inputs

The main repository
contains the build system. No module worktree, prior image, model, site file
or Git submodule is needed. See `delivery.json` for GitHub debs and the recipes for other pins.

| Repository | Ref | Consumer |
| --- | --- | --- |
| [RoboForge](https://github.com/horizon105457/RoboForge) | main | Product and Isar layers |
| [bsp-minicore-v2](https://github.com/horizon105457/bsp-minicore-v2) | main | Optional MiniCore BSP layer, [kas pin](../kas/minicore.yml) |
| [bsp-yr7635](https://github.com/horizon105457/bsp-yr7635) | main | YR7635 MAIN V20 layer, [kas pin](../kas/yr7635.yml) |
| [nm-network-access](https://github.com/horizon105457/nm-network-access/releases) | SHA-256 pinned deb | [Both shared products](../layers/meta-roboforge-modules/classes-recipe/roboforge-binary.bbclass) |
| [proxy-manager](https://github.com/horizon105457/proxy-manager/releases) | SHA-256 pinned deb | [Both shared products](../layers/meta-roboforge-modules/classes-recipe/roboforge-binary.bbclass) |
| [telemetry-agent](https://github.com/horizon105457/telemetry-agent/releases) | SHA-256 pinned deb | [Full](../layers/meta-roboforge-modules/classes-recipe/roboforge-binary.bbclass). The [source fixture](../tests/fixtures/recipes/telemetry.yml) tests the adapter separately. |
| [dronecan-tool](https://github.com/horizon105457/dronecan-tool/releases) | SHA-256 pinned deb | [Full](../layers/meta-roboforge-modules/classes-recipe/roboforge-binary.bbclass) |
| [camio](https://github.com/horizon105457/camio) | main | [Native video](../layers/meta-roboforge-camera/recipes-camera/integration/camio.inc) |
| [rkrobot-yolo](https://github.com/horizon105457/rkrobot-yolo) | main | [YOLO source](../config/modules.yml) |
| [rkrobot-llm](https://github.com/horizon105457/rkrobot-llm) | main | [Text inference](../config/modules.yml) |

[Kernel, U-Boot and rkbin](rockchip.md#source-inputs) use public Git
repositories. [Isar](../kas/base.yml) and its debsbom tool also use public Git.
The pinned builder comes from GHCR. A clean build needs Ubuntu archives,
including the gst-plugins-bad source, the MPP, librga and GStreamer plugin
archives, RKNN Toolkit2 from GitHub and RKNN-LLM from Gitee.
See [component notices](../layers/meta-roboforge-rockchip/NOTICE.md).
The development profile also needs the ROS 2 Noble ARM64 archive.
The optional ROS camera driver remains deferred and outside this product.

## Acquisition and release

Use `./build.sh prepare minimal` or `./build.sh prepare full` to fill
missing managed inputs before querying the product. Builds can also fill
gaps unless you pass `--offline`. This option only covers managed modules.
Preparing these inputs does not validate APT dependencies or build a disk.

| Input | Build source | Distribution boundary |
| --- | --- | --- |
| Ubuntu, ROS 2 | APT sources configured by the product | Archive contents can change. Record package versions for each release. |
| Network access, proxy | Project release debs with SHA-256 | Use the published packages without rebuilding on the target. |
| Kernel, U-Boot | Maintained forks pinned by commit | Keep the upstream notices, local patches and matching sources. |
| MPP, Rockchip GStreamer | Pinned upstream archives with local Debian changes | Review packaging changes separately from upstream code. |
| CamIO RGA | [Rockchip 1.8.0 header](https://github.com/airockchip/librga/blob/3f9fd5176be9e1e8d9aec9e1202a0168ff205175/include/rga.h) and COPYING | Keep the Apache-2.0 notice. No librga runtime is required by this plugin. |
| UnixFD | Ubuntu source archive and CamIO patches | Keep the upstream license and the three plugin changes together. |
| rkbin, Realtek | Rockchip history with separate DDR/BL31 pins and SHA-256 checks, Ubuntu firmware package | Review the actual boot and rootfs payloads before publishing images. |
| RGA, RKAIQ | Fixed upstream RGA archive and third-party GitLab RKAIQ deb | Local packaging. Review the upstream binaries, headers and any IQ files separately. |
| RKNN, RKLLM | Vendor runtime, headers and notices from pinned GitHub and Gitee revisions | Local packaging. Model weights are separate inputs. |
| CamIO, YOLO, LLM | Pinned Git commits for full | Review sources, linked libraries and redistribution separately. |

[BitBake configuration](../kas/base.yml) enables strict checksum checking
for fetchers that require a digest. Use SHA-256 for HTTP archives and files,
and full commit IDs for release Git sources. A digest identifies content.
Permission to redistribute a package or disk needs separate evidence.
Full includes Mali firmware and RKNN 2.5.0 from the pinned official Git repository.
Neither product includes model weights.

The RKNN and RKLLM runtime and development packages record both upstream
URLs and digests in `/usr/share/doc/<package>/SOURCE.roboforge`. The notice
is in the same directory as `copyright`. Check trusted packages offline with
`RF_NPU_DEBS=build/tmp/deploy/isar-deb/ubuntu-noble-arm64 ./build.sh test`.

## First build

A managed fetch or preview uses anonymous requests unless the batch
contains a module marked `private: true`. Public rate limits apply.
For private inputs, sign in to GitHub CLI on the host with read access
to the selected repositories. The launcher uses
that login in a short-lived fetch container. Git and curl read temporary
files in memory. Keep credentials out of recipes, URLs, logs and the
build environment. An ordinary managed cache hit needs no GitHub login.
See [optional BSPs](#optional-bsp-layer) for board source selection.

On a new machine with a reviewed recipe, run

```sh
./build.sh test
./build.sh prepare full
./build.sh plan full
```

Use [release updates](modules.md#release-updates) to refresh shared resources.
Managed GitHub release metadata and assets use curl with up to two retries
for transient failures and a 120-second retry window. The window controls
when another attempt may start. Each asset attempt can take up to 600 seconds.
Managed Git and [kernel](rockchip.md) transfers retry recognized network
failures twice and abort a transfer below 1 KiB/s for 90 seconds.
Authentication failures, missing releases and checksum mismatches require
investigation. Check the requested pin and access before retrying. Keep
the mirror cache private.

During host and target bootstrap, repeated APT delayed-item warnings are
counted after the first occurrence of each message. The summary reports
the number suppressed. Other diagnostics and the bootstrap exit status
are preserved.

### Full build prerequisites

The [registry](../config/modules.yml) selects compatible candidate revisions
of CamIO, YOLO and LLM. Each selected commit must be reachable anonymously from main for a public build. The source commits include CamIO's UnixFD preparation script,
the camera metapackage and the ABI 3 headers used by YOLO.
Review [vendor terms](distribution-boundary.md) before a build.
A successful prepare or plan does not verify an ARM64 installation.

## Optional BSP layer

CM5 Base uses the main checkout. On first use kas clones the selected
public repository into `layers/meta-minicore` or `layers/meta-yr7635`.
Use a fresh workspace when migrating from private or local BSP checkouts.
kas manages the remote URL and checkout, so keep independent changes in a
separate repository. The [MiniCore pin](../kas/minicore.yml) and
[YR7635 pin](../kas/yr7635.yml) select the exact revisions.

For MiniCore, the layer supplies
the machine, device tree inputs, IMU rules and sensor IQ recipe. The DTB
recipe consumes files from that checkout directly. There is no second BSP
mirror to seed in BitBake's download cache.
