# Build status

## ARM64 platform work

[Full hardware qualification](full-hardware.md) covers both CM5 carriers
and YR7635. All three minimal plans and both CM5 full plans pass. YR7635
still uses full-yr7635. Its default remains shared CPU and software media.
The published application revisions block full on RK3576 before fetching.
[Local F1-F5 candidates](full-convergence.md) passed all three Full plans
and both SoCs' application and CSI package checks. The RK3576 RT kernel
metapackage now provides the CamIO RGA ABI for the reviewed r11 kernel.
The standard kernel has no RGA ABI declaration. No candidate image was built.

RK3576 has package evidence for CPU isolation, RKNPU2, MPP, RGA, Panfrost,
generic CamIO and ISP39. CamIO CSI, YOLO and LLM changes remain local
candidates. Both platforms use [Mesa](desktop.md#gpu) with Panthor on
RK3588S and Panfrost on RK3576. YR7635 DTB r9 adds the GPU supply and
Panfrost interrupt mapping to r8 RGA2 support. GPU DVFS remains off. DTB r10 enables
both NPU cores with the RK806 supply and IOMMU. DTB r11 adds MPP, two
video encoder cores, one decoder and their IOMMUs. Both vendor firmware
trees confirm the supply assignments. MAIN V20 DTB r12 routes VP0 to HDMI.
The [display checks](desktop.md) cover the DTB and kernel only. DTB r13
selects the J21 I2C pin group. [Both camera inputs](full-convergence.md#f8-main-v20-相机)
stay disabled until a sensor and lens are selected. Both SoCs' CamIO and
kernel metapackages passed separate offline APT simulations.
With local package samples, 191 of 192 tests passed. The skipped ROS
camera dependency graph passed separately using historical package metadata.
Full uses the camera API package's existing video group rules for MPP and RGA.

The [earlier development images](platform-architecture.md#full) for CM5 Base
and YR7635 passed offline rechecks. The earlier YR7635 standard image also
passed an isolated kernel update rehearsal. No H-series image was built.
Board boot, timing, peripherals and acceleration remain untested.

## RC.2 development

The [F4 release review](full-convergence.md#f4-发布前复核) reproduced all six
candidate plans from restored sources. Anonymous preparation succeeded for
the current managed applications. The three replacement commits remain
local, MiniCore requires repository access and YR7635 needs a published BSP
pin. Keep the [RC.2 checks](rc2-governance.md) open for clean image builds
and track board acceptance separately.

## RC.1 frozen source candidate

[Integration commit b269c2a](https://github.com/horizon105457/RoboForge/commit/b269c2af4bf0350d98ac0d4a0298f2a13a8579a4)
is the tested source baseline for Orange Pi CM5 Base, Ubuntu Noble ARM64
and kernel `6.12.69-rf-rk3588-rt`. Board acceptance and binary redistribution
review remain open. No prebuilt image is offered here.

| Product | Installed packages | Cold build | Offline verification |
| --- | ---: | --- | --- |
| minimal | 236 | All 205 tasks passed in 35 min | Checksum list and default image check passed |
| full | 1,616 | Native image completed in about 110 min. Host export was recovered separately. | Checksum list and GNOME image check passed |

Times describe one Linux host with Docker already available. Both package
manifests matched their corresponding Wic manifests after sorting. These
checks do not establish boot, hardware operation or real-time performance.

## Repeating the check

Review [prerequisites and licenses](../README.md#build-prerequisites) and
[additional inputs](cloud-sources.md#full-build-prerequisites) first.
Start in a new private parent directory. Use a traversable checkout.

```bash
git clone https://github.com/horizon105457/RoboForge.git
cd RoboForge
git switch --detach b269c2af4bf0350d98ac0d4a0298f2a13a8579a4
./build.sh test
./build.sh build minimal
git clone --no-hardlinks . ../RoboForge-full
cd ../RoboForge-full
./build.sh test
./build.sh build full
```

Run the [delivery checks](../README.md#build) on each output. In the
acceptance run each project cache started empty. Neither build used a
GitHub login, manual kernel prefetch or an earlier image. Both fetched
one kernel commit automatically. Each host test run passed 127 tests and
skipped 19 requiring optional package or delivery fixtures.

The full build's outer session exited with status 143 while the original
container continued. Its captured console log ends at task 482 of 494.
After native deployment completed, the Wic, bmap and delivery metadata
were present. `./build.sh finish full` exported that same disk without a
second build. That RC.1 run did not verify a normal launcher exit.
Wait for the original job to finish before attempting recovery.

## Inputs and limits

- [CamIO](https://github.com/horizon105457/camio/commit/51c925e326c231130d768670d34461f19a830182),
  [YOLO](https://github.com/horizon105457/rkrobot-yolo/commit/6c8e1cf6d7a0d98904130f061f338fd4001339f9)
  and [LLM](https://github.com/horizon105457/rkrobot-llm/commit/0f25a0e60ce251909614e9077123a7c32bde82e6)
  match the [source and release pins](../config/modules.yml).
- The [launcher](../build.sh) pins the builder to
  `ghcr.io/siemens/kas/kas-isar@sha256:48726e0a4f40f98bd7da28410172a9e424f9f7ebea58a59d46f5da95aa5b7842`.
  [Isar](../kas/base.yml) is pinned to `d8a42c3ad4a68276012f68242b7edbb779de8f39`.
- Ubuntu repositories are live. Package counts and disk hashes can change.
  Keep [device identities](identity.md) and complete deliveries private.
  Follow the [distribution rules](distribution-boundary.md),
  [release checks](roadmap.md) and [board procedure](cm5-acceptance.md).
