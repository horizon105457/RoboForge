# Integrating a module

The [module contract](module-contract.md) defines product selection, installation
and build inputs. The development repository owns the application, packaging,
service units, notices and configuration migration. RoboForge selects versions
and deployment settings. APT resolves runtime dependencies.

## Site configuration

Keep the two services independent. A private overlay extending full can select
the original deb configuration format for each module. Both files replace their
packaged defaults. Omit the field or use `config_file: null` to use the defaults.

```yaml
modules:
  telemetry-agent: {config_file: local/rover1/telemetry-agent.conf}
  proxy-manager: {config_file: local/rover1/proxy-manager.conf}
```

For example, on a trusted development LAN with a station advertising its
hostname via mDNS, use the following separate files. Replace the example host
and ports locally. Confirm the board can resolve the name. Multiple interfaces
may yield different addresses. mDNS alone gives no wired priority guarantee.

```ini
TELEMETRY_HUB_URL=http://station.local:9100/telemetry
TELEMETRY_INTERVAL=5
TELEMETRY_LOCAL_BIND_HOST=127.0.0.1
TELEMETRY_LOCAL_BIND_PORT=9101
```

```ini
[proxy]
endpoint = station.local:8080
no_proxy = localhost,127.0.0.1,::1,.local
targets = shell
```

The files enter the rootfs task signature. They are installed under
`/etc/<package>/<package>.conf` as root, mode 0600 for telemetry and 0644 for
the proxy. Never put credentials in the proxy file. The image checks for one
HTTP(S) telemetry destination and runs the packaged proxy configuration check.
An HTTP destination enables unencrypted periodic reporting. The proxy remains
off until requested and the telemetry unit clears proxy variables.

The delivery manifest records the configured package names and file digests.
Use `./build.sh verify "$image" --require-config telemetry-agent proxy-manager`
to also fail on an absent override. Test fresh samples on the station and an
HTTPS request in a temporary proxied shell separately on hardware.

## Telemetry release

Full selects [telemetry-agent](../layers/meta-roboforge-modules/classes-recipe/roboforge-binary.bbclass).
Minimal omits it. The agent serves loopback metrics by default. Keep collection targets in site configuration.
Install the receiver separately on the collection host. A local overlay can omit the agent with
`modules: {telemetry-agent: {enabled: false}}`.

The [v0.2.0 release](https://github.com/horizon105457/telemetry-agent/releases/tag/v0.2.0)
contains both architecture-independent packages and SHA256SUMS. Run `./build.sh prepare full --refresh telemetry-agent` to refresh the agent alone. The Debian source fixtures below remain opt-in.

```sh
./build.sh build full telemetry-agent
RF_TELEMETRY_DEB="$PWD/build/tmp/deploy/isar-deb/ubuntu-noble-arm64/telemetry-agent/telemetry-agent_0.2.0_all.deb" ./build.sh test
```

For network, proxy, DroneCAN and telemetry tests, use a trusted deb
and its matching `.deb.json` receipt from a verified prepare job. The tests
look for the exact receipt in `cache/downloads/` first. In a clean checkout
keep the trusted receipt beside the external deb. A checksum supplied by
an untrusted party cannot establish provenance.

## Runtime APT indexes

Full enables `features.apt: {mode: binary}`. Derived recipes inherit this
choice. Select `apt: {mode: empty}` under `features` for the minimal policy
or for a build without access to the runtime archives. Both modes keep the
configured repositories and signing keys. No additional PPA is required for
Ubuntu Noble main/universe, updates, security or the ROS 2 Jazzy archive.

After Isar removes build-only sources and cleans the lists, a separate
[image task](../layers/meta-roboforge-products/classes-recipe/roboforge-apt-indexes.bbclass)
refreshes the signed runtime indexes before finalization. A fresh workspace
runs this step even on a rootfs install cache hit. A repository error fails
the task. The snapshot may change between builds. It includes compressed
binary indexes, omits translations and source indexes and does not download
packages. The flags apply only to this refresh. Normal device updates use
the device's APT settings. Run `sudo apt-get update` before installing from
an older image. Check `apt-cache policy python3-intelhex ros-jazzy-ros-base`
for candidates and archive origins.

## Install a package from APT

Use `packages` for distro packages (IMAGE_PREINSTALL). Lists replace inherited
lists. Use `native` for platform recipes or local model bundles (IMAGE_INSTALL),
for example `native: {rkrobot-libcanard-dev: {}}`. Keep managed applications
in `modules`. Site-specific inputs stay with the selected module or native recipe.

## Release updates

Use the [shared registry](../config/modules.yml) for common modules.
Declare robot-specific modules in a local recipe or a local fragment loaded
through `extends`. See the [ROS 2 example](ros2-modules.md).

```sh
./build.sh prepare full
./build.sh prepare full --refresh --check
./build.sh prepare full --refresh dronecan-tool
./build.sh show full dronecan-tool
./build.sh build full dronecan-tool
```

Shared products pin four release packages by version and SHA-256 across
the two profiles. Full also selects CamIO, YOLO and LLM by source commit.
Refresh checks the configured inputs and leaves the registry unchanged.

For custom dual-channel modules, prepare and build try a verified local
package, then a local source.
Only a cache miss requires an upstream lookup. Refresh starts upstream.
A failed authorization or integrity check stops selection. Preview queries
metadata without downloading packages or updating mirrors.

Compare `refreshed` with `selected`. A local release can still take priority
over a newly fetched source. For shared products update both `deb.version` and
`deb.sha256` together or select an explicit `source.commit`. Disable the other channel to
require one source. Products share the download cache. Keep each release
deb with its adjacent `.deb.json` record of origin and digest.

Queries and `build PRODUCT [RECIPE] --offline` require local managed inputs.
Other build dependencies can still need the network. See the
[access guide](cloud-sources.md#first-build).

## Import a released deb

The [generic binary provider](../layers/meta-roboforge-modules/classes-recipe/roboforge-binary.bbclass)
keeps native license and machine constraints. It uses dpkg-prebuilt to import
the original package. Release tags follow vX.Y.Z. Assets must match
NAME_VERSION_arm64.deb or NAME_VERSION_all.deb and have a SHA-256 digest.
Verify the deployed file against the recorded release digest. See [network access](network-access.md),
[proxy management](proxy-manager.md) and [telemetry](#telemetry-release).

Each release registration selects a single package with the module name.
Other assets in the same release are ignored. Set `deb.version` and
`deb.sha256` together. Compare the reviewed asset digest against the
publisher's SHA256SUMS before changing either pin. Configure `deb.depends`
as a list of additional Isar providers when needed. Debian resolves runtime
dependencies. A source package can produce several binary packages.

To compare every expected release module in a trusted job with the filenames,
metadata and SHA-256 digests recorded in its adjacent `build/product.yml`, run

```sh
RF_RELEASE_DEBS=build/tmp/deploy/isar-deb/ubuntu-noble-arm64 ./build.sh test
```

For new projects set `github` and the enabled channels in the module mapping.
Use `private: true` only for private GitHub inputs. Set `license` to the
reviewed license identifier (default CLOSED). Join multiple applicable
licenses with ` & `, as in `MIT & Apache-2.0`. Optionally set `machine` to
a compatible machine override such as `rk3588`. Leave the architecture
unset for compiled applications. Keep site-specific files outside Git.

## Build a module from Git

```yaml
modules:
  motor-status:
    github: example/motor-status
    enabled: true
    source: {branch: main, build: debian}
```

Use `build: debian` for a Debian source tree, [ros2](ros2-modules.md) for
ament_cmake or `recipe` for an existing Isar recipe. Use `architecture: all`
only for architecture-independent Debian builds. Register source-only projects
without a deb channel. Set `deb: {enabled: false}` to force source for a
dual-channel project. The `install` list selects top-level output packages.
An empty list enables a dependency without installing it directly.
Use `source.depends` for BitBake providers built in this job, for example
`[rockchip-rkllm-dev, rockchip-npu-access]`. Use `source.provides` for
additional package names. Debian Build-Depends and Depends remain in the
component. Standard modules need no edits to scripts or classes.

### Dedicated recipe

Inherit roboforge-module and set RF_MODULE when the project differs from PN.
See [CamIO](../layers/meta-roboforge-camera/recipes-camera/integration/camio.inc).
Keep normal BBFILES, PROVIDES, DEPENDS and third-party checksums in the layer.
The registered project supplies branch and commit to every selected recipe.
Only ordinary full Git mirrors are supported. Git LFS and submodules need
separate review. Use native license metadata and keep third-party notices.

### Build and package checks

The module declares `Architecture`, [`Build-Depends` and `Depends`](https://www.debian.org/doc/debian-policy/ch-relationships.html) in
`debian/control`. Use `all` for architecture-independent packages, `any`
for portable compiled code or an explicit list such as `arm64` for a limited
set of targets. Follow [Debian Policy](https://www.debian.org/doc/debian-policy/ch-controlfields.html#architecture).
Isar supplies the build and host architectures to sbuild. APT and dpkg
handle package dependencies and architecture compatibility.

Keep extra checks specific to a module in its configure step or CI. For
cross builds, use the target toolchain and `DEB_HOST_ARCH`. Package metadata alone cannot establish
board compatibility or CPU feature support. Update the module's Debian
version when publishing changed binaries so APT can order upgrades.

## Ubuntu package selection

Products use `--no-install-recommends`. The Ubuntu product layer supplies one
[target APT preference](../layers/meta-roboforge-products/conf/distro/ubuntu-transitions.pref)
for all package names and architectures. Versions matching the common
`<epoch>:1snap<revision>` convention get priority 1. A regular deb with the
usual priority wins. If the transition is the only candidate it remains
eligible, and other naming schemes are unaffected.

See [APT preferences](https://manpages.debian.org/bookworm/apt/apt_preferences.5.en.html).
A dry run cannot confirm installation, upgrades or service readiness.
