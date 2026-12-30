# RK3588S sources and notices

RoboForge's original recipes, configuration and documentation are GPL-3.0-or-later.
The following inputs retain their project licenses and notices. See the [GPL version 2 text](../../LICENSES/GPL-2.0.txt) for the patches
identified below. File-level license identifiers retain their original scope.
The initial integration was adapted from RK-Robot-SDK, OrangePi CM5 MiniCore v2. The
original path descriptions in imported patches describe that integration.

| Component | Origin and terms |
| --- | --- |
| Linux | [develop-6.12-rkrobot-core](https://github.com/horizon105457/kernel/tree/develop-6.12-rkrobot-core) on [Rockchip Linux](https://github.com/rockchip-linux/kernel) 6.12.69, vendor base `470f9dccbdc42e7b8a824d0a5c5640a10e9457d2`. GPL-2.0-only for the kernel. |
| Driver changes | Linux patch series from `recipes-kernel/linux/files/` in the previous SDK. Project contributions to Linux use GPL-2.0-only, with existing file-level notices preserved, including InvenSense GPL-2.0-or-later code. Patches 0001 and 0005 concern RKNPU, 0003 and 0007 the IIO IMU, 0008 RGA3. |
| CM5 and Base | Core DTSIs from `bsp-orangepi-cm5` commit `565e75993918`. Carrier adapted from [Orange Pi OP6.1](https://github.com/orangepi-xunlong/linux-orangepi/blob/f6eedab0cbe9b4be3f855661a0a7e7008812d40a/arch/arm64/boot/dts/rockchip/rk3588s-orangepi-cm5.dts), GPL-2.0-or-later OR MIT. GPU OPP provenance is recorded in the DTSI. |
| MiniCore board | `bsp-orangepi-cm5` supplies a pinned BSP layer with its machine, DTB append, DTS, DTSI, Kbuild, IMU rules and IQ recipe. The Linux device trees retain their dual GPL-2.0-or-later OR MIT notices and Orange Pi provenance. See the [board source selection](../../docs/rockchip.md#source-inputs). |
| U-Boot | [rk35xx-cm5](https://github.com/horizon105457/u-boot/tree/rk35xx-cm5) from the [Radxa U-Boot](https://github.com/radxa/u-boot) line. Project U-Boot additions use GPL-2.0-or-later, with the existing file-specific notices preserved. The MiniCore patch in the board repository cites source object `d61648bd0640a3588c6327ae8b8f2da156e33874`. The SPLL patch retains Heiko Stuebner's original commit and attribution. |
| DDR and BL31 | [Rockchip rkbin](https://github.com/rockchip-linux/rkbin). Review and accept [LICENSE](https://github.com/rockchip-linux/rkbin/blob/3e288fe814e059dd06833495f845cab04ac20a5c/LICENSE) before fetching. The build-input package carries the original terms. No firmware binaries are included in this source tree. |
| Mali G610 CSF | [Arm firmware licence](https://gitlab.com/kernel-firmware/linux-firmware/-/raw/552ed9b8d523588116adf4193bb4a40813bc0fc7/LICENCE.mali_csffw). GPU-enabled builds fetch firmware and terms directly from linux-firmware. Review and accept the terms before fetching. The binary package carries the unmodified licence. Keep packages, images and shared caches private pending separate redistribution review. |
| MPP | [Rockchip MPP](https://github.com/rockchip-linux/mpp/tree/0986d01294d5c2449c14cf13af9b740368c33967), built from source with Debian packaging adapted from RK-Robot-SDK. |
| RKAIQ | [RK3588 package 6.33.0](https://gitlab.com/rk3588_linux/linux/debian/-/tree/6469fce266584e13b8eaf37a496399d2040c6601/packages/arm64/rkaiq). Mixed header notices include written-permission requirements. The runtime recipe removes DT_RPATH. Do not redistribute the SDK or modified library pending written clearance. See [distribution review](../../docs/distribution-boundary.md#rkaiq-6330). |
| RGA | [Rockchip librga](https://github.com/airockchip/librga/tree/2b32edcb97b601b25683e2941d888c8515da6d55), [Apache-2.0 text](https://github.com/airockchip/librga/blob/2b32edcb97b601b25683e2941d888c8515da6d55/COPYING) and headers. Review the prebuilt ARM64 library before redistribution. CamIO uses only the unmodified [1.8.0 ioctl header](https://github.com/airockchip/librga/blob/3f9fd5176be9e1e8d9aec9e1202a0168ff205175/include/rga.h) and its [Apache-2.0 license](https://github.com/airockchip/librga/blob/3f9fd5176be9e1e8d9aec9e1202a0168ff205175/COPYING). The plugin calls the driver directly. |
| GStreamer integration | [Rockchip MPP plugin mirror](https://github.com/JeffyCN/mirrors/tree/a0d45af504099b4b82f3d3377019a63d357e7cef), built from source with Debian packaging adapted from RK-Robot-SDK. |
| NPU access | Device rules, post-install hook and diagnostics adapted from local npu-access commit `5dc8099372639a6e49d65ef3ff78a47470c14eda`. Project owner confirmed GPL-3.0-or-later for these three files. |
| RKNN | Review and accept the [RKNN SDK license](https://github.com/airockchip/rknn-toolkit2/blob/2c723177a94fac65cbc036d722907ddbc91980cf/LICENSE) before downloading RKNN Toolkit2. ARM64 runtime and API headers 2.5.0. The SDK terms limit permitted uses. The full image contains runtime, header and Lite2 files. Do not assume permission to republish them. |
| RKLLM | [RKNN-LLM 1.2.3 terms](https://gitee.com/airockchip/rknn-llm/blob/f7df8e5de9b40dc7aaa66194cf14d4895aaf159a/LICENSE). Preserve Rockchip conditions, disclaimers and MIT notices for ggml and llama.cpp with the ARM64 runtime and headers. Model rights are separate. |

Recipe `SRCREV` and kas repository commits identify the precise Git inputs. Upstream links identify
lineage and do not guarantee that local development commits are published.
Review redistribution terms for firmware, including firmware embedded in boot
images, and provide corresponding source and notices before any distribution.
