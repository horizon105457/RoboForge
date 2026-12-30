# ARM64 Full 配方与硬件适配治理（H1–H10）

本计划接续[多 SoC 分层与 Y1–Y4](platform-architecture.md#full)。适用范围为 Linux 6.12、Ubuntu Noble ARM64、Orange Pi CM5（RK3588S，CM5 Base 和 MiniCore V2）与 YR7635（RK3576，MAIN V20）。初始证据为 2026-12-30 两份 Full 开发镜像的离线验收。共有 1,586 个同名同版本包。YR7635 只有共享 CPU 和软件媒体路径，GNOME 已安装，未启用显示。三板均未实板验收。

## 产品契约

**配方名只标识产物。系统行为由最终配置决定。** 按默认配置、父配方、当前配方、显式 CLI 覆盖依次合并。映射递归合并，列表替换。仅增加 `--board`，在继承完成、选择平台和下载依赖之前覆盖内存中的顶层 board。显式覆盖本地配方也遵循此规则。禁止改写源文件、生成另一份产品或根据板型静默关闭功能。

```sh
./build.sh show full --board RK3588s-opiCM5-base
./build.sh plan full --board RK3588s-opiCM5-minicoreV2
./build.sh prepare full --board RK3576-yr7635
./build.sh build full --board RK3576-yr7635 linux-rockchip
./build.sh build full --board RK3576-yr7635
./build.sh finish full --board RK3576-yr7635
```

对外板名统一用于配方 board、命令行和新交付的 board 字段。输入可用全小写，历史名称继续可用。内部 BSP、MACHINE、DTB 和 Debian 包名保持稳定。

| 对外板名 | 现有 MACHINE 和兼容输入 | 硬件范围 |
| --- | --- | --- |
| `RK3588s-opiCM5-base` | `orangepi-cm5-base` | Orange Pi CM5 + Base |
| `RK3588s-opiCM5-minicoreV2` | `orangepi-cm5-minicore-v2` | Orange Pi CM5 + MiniCore V2 |
| `RK3576-yr7635` | `yr7635-main-v20` | YR7635 MAIN V20，4 GB + 64 GB eMMC |

短名固定对应当前硬件，后续不兼容修订新增明确标识。板名不用于推断驱动能力。

以上是接口目标，整盘与实板各自单独授权。默认板型由配方继承。所有 Full 实例仍导出到 `output/full-<UTC>/`，交付元数据分别记录 recipe、machine、SoC、核心板、变体和实际选择。更名、复制配方不应改变根分区选择、运行策略、包集合或验收要求。允许标识、构建时间与按策略生成的凭据不同。恢复时保护未导出 Wic，核对已保存的有效配置及板型。保留现有单工作区、锁和缓存，不能安全切换时拒绝复用。历史交付按其当时的记录核验。

H1 先支持覆盖与明确拒绝，现有 `full-yr7635` 是保留的开发入口。统一 Full 需要满足完整契约，在驱动尚未就绪时，`full --board RK3576-yr7635` 必须明确失败。阶段性测试用显式配置，不在解析器中内置降级。H10 完成后只保留正式共享产品 minimal 和 full。允许自定义配方，沿用现有本地文件隔离。

## 各批修改范围、依赖与验收

| 批次 | 前置与优先级 | 修改范围和归属 | 当批验收 | 后续验证 |
| --- | --- | --- | --- | --- |
| H1 | 现有双平台基线，P0 | 集成仓库 build.sh、scripts/product.py、modules.py、init_local.py、delivery.py、镜像元数据和验收脚本。复用同一解析入口 | CLI 与手改 board 等价，改名无功能差异。未知板、错误组合在取源前失败。工作区、恢复和导出不串板。旧交付可读 | 独立整盘验证导出、分区和恢复 |
| H2 | H1，P0 | Rockchip realtime.inc、现有 CM5 策略与 RK3576 策略共用安装逻辑。隔离参数追加，保留 earlycon | shared 无包无隔离参数。isolated 初选普通核 0–5、实时核 6–7。检查 IRQ、工作队列 3f、systemd slice、串口。RK3576 不复制 policy6 或固定空闲状态 | 核对频率域、IRQ、空载与组合负载延迟 |
| H3 | H1，P0 | rk3576.cfg、RKNPU 内核补丁、recipes-npu、npu.inc、模型平台及权限。分别验证现有 RKNN 2.5.0 与 RKLLM 1.2.3 | 两种内核包、DRM GEM、IOMMU、DMA-BUF、驱动补丁 0001 和 0005、运行库与头文件、Python、普通用户规则。RKNPU3 关闭。未验证组件保持禁用 | 驱动绑定、双核掩码 0x3、三核 0x7、并发和错误恢复 |
| H4 | H1，P0 | recipes-multimedia、内核元包、multimedia.inc。优先复用现有 MPP、librga 1.10.6、GStreamer 插件 | 单包、SONAME、开发头、插件加载与软件路径。核实 RGA2 ioctl、格式和 DMA-BUF，未经验证不得复制 RGA3 的 rockchip-rga-abi 1.3.13 声明 | H.264/H.265、转换结果、硬件路径、泄漏及 IOMMU |
| H5 | H1，P0 | gpu.inc、内核片段、固件和图形依赖。统一 Mesa，CM5 选 Panthor，RK3576 选 Panfrost | 检查真实 GPU 匹配、编译配置、DRI/EGL/GBM、固件和驱动互斥。只选已确认的实现，桌面与渲染分开 | render 节点、离屏 EGL、排除软件回退，HDMI 交 H9 |
| H6 | H4，P0 | CamIO 上游及 meta-roboforge-camera。分离通用帧发布、UnixFD、预览、SCAM、Camera API 与 ISP30 元包。修正 RGA3 固定核心 | 通用组件独立安装。先评估现有 ioctl，再评估 librga。RGA2 格式、对齐、越界、拒绝路径、ARM64 测试帧及生命周期，保持 RGA3 | 持续 DMA-BUF 传递和图像正确性 |
| H7 | H3、H4、H6 公共 API，P1 | YOLO、LLM 各自的转换器、运行程序及模型清单，集成模块白名单与模型配方 | 显式模型目标、错误平台与越界核心拒绝。保持命令与服务一致，默认无权重、无自动启动 | 真实模型结果、吞吐、4 GB 内存压力与不足时行为 |
| H8 | H6，P1 | 复用 CamIO 已有 ISP39 后端。按 RF_ISP 选择 ISP30/39 头、库、CSI 包。驱动配方管理版本 | 可信授权来源、独立构建、元数据布局、错误 ABI 拒绝和 ISP30 回归。IQ 跟随具体模组，OV13850 疑点见独立 BSP 固件记录 | RAW、3A、校准和连续出帧 |
| H9 | 各自驱动批次，P1 | 独立 BSP。先核 PMIC、OPP、时钟、IOMMU 与 eMMC/串口，再分设备启用 NPU、媒体、GPU、显示、通信和 CSI | 使用现有 SoC DTSI，核心板接供电与固定资源，载板接 PHY、GPIO、连接器和传感器。逐项核对 DTB、资源与冲突。无接线证据不批量打开节点 | 按硬件逐项上板，再测温度、IRQ 和组合负载 |
| H10 | H1–H9 对应要求均成立，P0 | 将有效公共项收回 full.yml，迁移本地继承和指南，退出 full-common 与 full-yr7635 新建入口，保留历史交付读取 | 三板 minimal/full 的 show 和 plan。仅改 board 即选择对应实现。对比包版本、账户、SSH、服务、启动和更新。无隐式降级 | 三板分别授权整盘，实板和性能单列 |

## 执行和回撤

- 每批先检查各仓库分支、索引和改动，审查差异，运行 `./build.sh test` 并记录跳过项。涉及产品或 Layer 时串行执行 show 和 plan，驱动包只构建目标 recipe。独立工程先验证再更新集成版本引用。经明确授权逐批提交到本地，单独记录各仓库回撤点。
- 验收分为 V1 主机及原生计划、V2 实际单包、V3 整盘及离线、V4 硬件功能、V5 性能与稳定性。H1 本阶段要求 V1，H2–H8 要求适用的 V2。QEMU 仅证明用户空间路径。无实板时保留 V4/V5 待验状态。
- 可选整盘检查点为 H1 后的 minimal、H2–H5 后的开发配方和 H10 的统一 Full。本轮不授权整盘、刷写、部署或实板操作。不以旧镜像、解包内容或交付物为构建输入。
- 保持默认密码认证、登录密钥生命周期、首启主机身份、单项零等待 extlinux、独立 BOOT 与可维护内核。驱动版本与补丁归配方。SoC 声明实现，BSP 提供接线，产品只声明所需功能。沿用现有 YAML、kas、BitBake overrides 与 Debian 依赖，不增加通用覆盖语言或驱动数据库。

## 三板推进与回撤点

CM5 Base、MiniCore V2 和 YR7635 同等纳入每批适用的检查。MiniCore V2 复用 CM5 核心板及 RK3588S 驱动，保留独立 BSP、启动策略与外设。H1 覆盖默认 I2C5、显式 UART1 互斥、unattended 引导和双网口策略。H2–H5 两块 CM5 的软件栈和 CPU 策略一致，分开检查 DTB、启动元包及板级 I/O。H6–H8 核对 MiniCore 的 OV13855 和 IQ 选择，不能泄漏到 Base。H9 分别验收 CAN、IMU/UART、以太网、无线和 CSI。H10 三板逐个验收，缺少独立 BSP 必须报告，不用 Base 的结果替代。

- 集成基线 `3e0e7ae`，YR7635 BSP `b109ee8`，MiniCore V2 固定提交 `b172274`。前两项在本轮补交，历史镜像仍按原始快照记录。恢复时从对应提交建立独立工作区，勿覆盖现有工作树。

## H1 结果

- V1 完成。三板 minimal、两块 CM5 的 full、YR7635 的 full-yr7635 均通过原生 show 和 plan，MiniCore UART1 变体另验。默认 I2C5、unattended、minicore-network、IMU 和 camera-iq-ov13855 选择正确。统一 full 指向 RK3576 时仍在取源前拒绝未提供的能力。
- 主机及可信包样本共 179 项。首次带样本跳过 4 项，另以 Base Full 中的公共包单独复测通过 3 项。剩余 ROS 相机依赖图缺独立包样本。覆盖配方更名、板名兼容、手改等价、跨板恢复、错误导出及 Docker 账户策略。两份历史 Full 交付通过新板名离线复验，含 ARM64 robot、mDNS 及 Base inference。新镜像尚未构建。
- 根 PARTUUID 从配方名派生改为按内部板型、内核、激活功能和模块名派生。升级后首次改变，软件选择相同的复制配方仍可能共享标识。重试时重复原板型参数，旧版缺少板型记录的 build/ 需先移存。新交付以实际请求包、启动策略和硬件元数据验收，历史镜像保留旧检查。

## H2 结果

- V1/V2 完成。CM5 两板 full、YR7635 开发配方 shared 和 isolated 变体均通过 show/plan。隔离模式保留 ttyFIQ0 与 RK3576 earlycon。仅 SoC 内核目标不开放镜像级策略。原 full-yr7635 默认仍为 shared，可通过派生配置显式选择 `features: {realtime: {mode: isolated}}`，参考 [测试配方](../tests/fixtures/recipes/yr7635-isolated.yml)。
- 在独立快照分别以 MiniCore V2 和 YR7635 构建 roboforge-cm5-realtime 和 roboforge-rk3576-realtime。解包核对 systemd 依赖、管理器、三个普通 slice、实时 slice 和工作队列 3f。既有 RK3576 RT 内核包确认 CPU_ISOLATION、NO_HZ_FULL、RCU_NOCB_CPU、CPUSETS 均内建。
- 固定内核 008bd5ef 的 rk3576.dtsi 描述四个 A53 和四个 A72，后四核共享 cluster1 OPP。暂选 0–5 处理普通任务、6–7 留给实时负载。仅 CM5 保留 policy6 和 idle 调整。RK3576 调频、逻辑 CPU 编号、实际 IRQ 与延迟仍需实板确认。

## H3 结果

- RK3576 和 RK3588S 复用 [RKNPU2 功能配置](../layers/meta-roboforge-rockchip/conf/rknpu2-features.yml)、运行库、权限规则和内核补丁 0001、0005。版本由运行库配方固定。模型平台分别为 rk3576 和 rk3588。固定内核中 RK3576 的核心掩码是 0x3，不能继承 RK3588 的 0x7 上限。YOLO、LLM、模型和硬件节点仍未开放给 RK3576。
- V1/V2 通过。RK3576 standard 和 RT 单包 6.12.69+rfr10 均通过 ARM64、DTB 依赖和配置检查。RKNPU、DRM GEM、DMA-BUF 和 Rockchip IOMMU 内建，RKNPU3 关闭。三板 show/plan 通过，YR7635 使用[显式 NPU 变体](../tests/fixtures/recipes/yr7635-npu.yml)，保留原过渡产品默认值。
- 本机无样本测试 182 项，161 项通过、21 项可选样本跳过。另行构建 RK3576 的 rockchip-npu-access、RKNN 2.5.0 运行库、开发头和 Lite2，以及 RKLLM 1.2.3 运行库与开发头。实际单包通过源码摘要、许可文件、组与 udev 规则检查。用 Noble ARM64 依赖和 QEMU 验证 Python 3.12 导入 RKNNLite 及两库入口符号。早期直接启动非 PIE Python 失败，改用其 ELF 解释器，隔离内核编译负载后两套包复测通过。未调用推理或设备。
- 后续复测在根目录设置 RF_NPU_DEBS（Isar 的 ubuntu-noble-arm64 包目录）与 RF_ARM64_DEPS（可信 Noble 依赖目录），运行 `./build.sh test --require test_inference.VendorPackages`。用 RF_INFERENCE_DEBS 指向相同的 Isar 包目录可单跑 `test_inference.InferenceTests.test_npu_access_package`。上板前需另核电源、时钟、IOMMU、节点绑定和普通用户模型执行。

## H4 结果

- V1/V2 通过。复用 MPP 0986d01294d5、librga 1.10.6 及 GStreamer a0d45af50409。共享配置由 [媒体功能](../layers/meta-roboforge-rockchip/conf/rockchip-media.yml)与 [SoC 包选择](../layers/meta-roboforge-rockchip/conf/machine/include/rockchip-media.inc)提供。两块 CM5 full、YR7635 软件媒体及[显式硬件媒体变体](../tests/fixtures/recipes/yr7635-media.yml)的 show/plan 通过。主机测试 183 项，162 项通过，21 项缺可选样本。
- 实际构建 gstreamer-rockchip 及 MPP、RGA 运行和开发依赖。核对 AArch64、SONAME、rk_mpi.h 和 im2d.h。用两平台包分别运行现有 vision_smoke，OpenCV 阈值运算、GStreamer 三帧软件管线和插件描述符均通过。QEMU 下 MPP 报无法识别 SoC 和分配器，未执行编解码或 RGA 硬件转换。
- 固定 MPP 源码的 osal/mpp_soc.c 已列出 rk3576。两个内核包均内建 ROCKCHIP_MPP_SERVICE 和 ROCKCHIP_MULTI_RGA。rk3576.dtsi 的两颗 RGA2 由 drivers/video/rockchip/rga3 下的多核驱动匹配。用 AArch64 编译器对比固定内核头与公开 rga.h 1.8.0，40 个 ioctl、结构大小、字段偏移和核心常量一致。RGA2 调度位为 4 和 8，CamIO 仍指定 RGA3 的 1。内核中版本为 1.3.13，不据此为 RK3576 元包声明 rockchip-rga-abi。下一次内核构建合并验证 DMA-BUF 导入生命周期补丁 0008。

## H5 结果

三板使用[统一 GPU 验收标准](desktop.md#gpu)，按板记录结果。统一 Mesa 后，两块 CM5 的 full、yr7635-gpu、full-yr7635 和 minimal 共五组 show/plan 通过。两平台已有 RT 内核包的模块、索引和驱动互斥检查通过。旧版 CM5 Base 和 YR7635 开发镜像通过离线复核，后者未选 GPU。新交付字段通过测试样本验证。本次未构建整盘或上板。

以下为 H5 初次构建证据。

- V1 和 RT V2 通过。两块 CM5 继续使用 Panthor 和固件。YR7635 [GPU 变体](../tests/fixtures/recipes/yr7635-gpu.yml)使用 Panfrost，不安装 Panthor 固件。三板复用 Mesa DRI、EGL、GBM 和 render 组。四组 show/plan 通过，包含 YR7635 原软件配置。主机 184 项，163 项通过，21 项缺可选样本。
- RK3576 RT 单包 6.12.69+rfr11 实际生成 panfrost.ko，modinfo 别名匹配 DTB 的 arm,mali-bifrost。MALI400、MALI_MIDGARD 和 DRM_PANTHOR 均未启用。保留 H3 配置并合入多核 RGA 导入生命周期补丁 0008。standard 本轮只验证至 r10。Noble ARM64 Mesa 25.2.8 包含 panfrost_dri.so 和 panthor_dri.so。模块别名和 DRI 文件只证明候选栈已具备加载条件。
- YR7635 的 GPU 节点仍关闭。启用前复核 RK806、mali-supply、双时钟、OPP 与电源域。实板需测 render 节点和离屏 EGL 渲染器，排除软件回退。GNOME 安装与显示输出独立验收。

## H6 结果

- [YR7635 通用 CamIO 用例](../tests/fixtures/recipes/yr7635-camio.yml)显式选择发布、预览、SCAM、Camera API 开发包。仅在这个测试配置中放开 CamIO 的机器范围。沿用已发布的 51c925e。两个 CM5 full 保留 rk-camio-full 和 ISP30。仅 MiniCore V2 选择 camera-iq-ov13855。三板 show/plan 通过，主机 186 项中 164 项通过，22 项缺可选样本。
- 在独立快照使用相同有效配置实际构建 YR7635 的 rk-camio 0.6.7 和 UnixFD 1.24.2+r7。两平台单包通过通用依赖检查。发布、预览、SCAM 和 Camera API 不依赖 ISP30 或 RGA 插件。源包同时产出独立的 rk-camio-rga，仍要求 rockchip-rga-abi 1.3.13，YR7635 不选装它。未做整盘安装验收。
- CamIO 独立候选 ff05da8 将 ioctl 的核心掩码置零，由 6.12 多核驱动按格式、尺寸和内存约束选择可用核心。QEMU AArch64 覆盖 YUY2、连续和分离 NV12、步长、边界、请求、慢客户端与槽位归还。未执行硬件转换或 MPP 编码。保留原有布局限制、内核版本检查和包依赖。RGA2 实际格式、跨 4 GB 地址限制、DMA-BUF 和两代硬件回归仍待验。

## H7 结果

- 独立候选 YOLO f0a0b1b、LLM e721d10 通过主机和 AArch64 交叉编译及 QEMU 测试。两个转换器增加 `--platform rk3576`，旧流程默认 rk3588。工具调用与清单目标一致，9 项模拟转换器测试通过。未转换真实模型。
- 启动及 `--check` 读取设备树 compatible 的完整条目，rk3588s 和 rk3588 共用模型目标。无可识别目标或两种目标冲突时拒绝。YOLO 单核默认选最后一核，RK3576 为 1，RK3588S 为 2。已有配置显式写 2 时不能挪到 RK3576。LLM 校验转换核数，CPU 亲和性仍独立设置。模拟接口验证了模型平台、核心上限、损坏模型拒绝、视频、Camera API 元数据与服务请求。模拟不证明硬件性能。
- 复测方法为提供可信的 RF_INFERENCE_DEBS、RF_ARM64_DEPS 和 RF_INFERENCE_CAMERA_DEBS，按需另设 RF_RGA_DEBS。用 RF_INFERENCE_WORKTREE 指向含两个独立副本的父目录，分别设 RF_INFERENCE_PLATFORM=rk3576 或 rk3588，运行 `./build.sh test --require test_inference.InferenceTests.test_inference`。QEMU 使用隔离的 compatible 测试文件。交付检查则取实际导出 DTB。
- 两个 SoC 的 show 分别公开 RF_NPU_CORES=2 和 3。模型配方校验整数核数及 YOLO 单核约束。用独立合成输入验证 CM5 LLM 三核通过、四核被原生解析拒绝。没有交付权重或启用服务。候选提交仅保存在本地独立仓库，均未替换公共配置。RK3576 的应用和模型入口仍关闭，待可获取版本、安全使用条件与实际单包核验。

## H8 结果

- [同一固定提交](https://gitlab.com/rk3588_linux/linux/debian/-/tree/6469fce266584e13b8eaf37a496399d2040c6601/packages/arm64/rkaiq)下，RK3576 和 RK3588 各有一份 6.33.0 ARM64 deb。分别固定下载文件名和摘要，共用取源、提取头文件、打包与 RPATH 清理逻辑。RK3576 使用独立的 rockchip-rkaiq-isp39-headers 和 rockchip-rkaiq-isp39-runtime。两包已按 YR7635 构建，未安装原包的服务或 IQ。保持 ISP30 的包名与路径。见[使用边界](distribution-boundary.md#rkaiq-6330)。
- CamIO 独立候选 2f7b954 复用现有 CSI 源和 ISP39 适配器，新增独立 Debian 包装。在隔离快照将候选的 rockchip/isp39 包装目录与固定源 51c925e 组合，实际构建 rk-camio-csi-isp39 0.1+r1。包依赖 6.33.0 系列的 ISP39 运行库，与 ISP30 冲突。独立插件和 platform.so 的入口在 QEMU 中加载成功，适配器能在私有目录加载清理过的 SDK 并解析符号。另用原 RK3588 专包回归 ISP30 的 ARM64 编译与安装。未执行 3A 或取流。
- 内核 008bd5ef 的 isp_params_v39.c 和 isp_stats_v39.c 均按 unite_div 计算区长。用 AArch64 分别编译内核 UAPI 与专包头文件，单实例参数区均为 13,827 字节，统计区均为 13,562 字节，按 16 字节对齐后为 13,568 字节。用实际适配器构造器再次核对。两种 ABI 的选择与错配拒绝、模拟 G_FMT 失败及不匹配长度均通过。仅支持单实例。保留多实例拒绝、手动曝光限制和模组 IQ 核查。
- 复测可设 RF_ISP39_DEBS 为可信的 ubuntu-noble-arm64 单包目录，执行 `./build.sh test --require test_camera_packages.ISP39Packages`。对外版本仍需发布 CamIO 候选并核实可获取性。随后在 meta-roboforge-camera 沿用 camio.inc，限定 rk3576 和 RF_ISP=isp39，设置 S 为 `${WORKDIR}/source/rockchip/isp39`，依赖 rk-camio 和上述两个 ISP39 包，在 do_prepare_build 中于 S 运行 `sh prepare.sh`。禁止将临时副本或其路径作为发布输入。

## H9 资源复核与 H10 合并条件

后续批次与验收以 [F1–F10](full-convergence.md) 为准。

2026-12-30 的检查止于已有单包、模拟和原生计划。未新建整盘，未连接设备。为避免将安装能力误作板级功能，按下表决定何时合并。

| 验收对象 | 已验证 | 尚未通过 |
| --- | --- | --- |
| 三板 minimal、两块 CM5 full | 各自 show/plan。两块 CM5 均为 Panthor、ISP30、三核 NPU，单独选择板级 DTB 和 IQ | 变更后的整盘及硬件 |
| YR7635 开发配置 | full-yr7635 仍为 GNOME、共享 CPU、软件媒体。分步测试配置可选隔离、NPU、MPP/RGA、Panfrost 和通用 CamIO。两个内核 profile 的原生计划通过 | 正式 full 和全部硬件 |
| 独立组件 | CamIO 核心选择、ISP39 包装、YOLO 和 LLM 均有本地候选。公开固定源未变 | 上游版本可获取性和最终集成单包。实际模型、相机和压力测试 |
| YR7635 BSP | 在与 Y2 摘要相同的 standard、RT DTB 包上复核双 NPU 中断、GPU 时钟、OPP、六组 IOMMU、MPP 服务和禁用状态。两个 DTB 摘要相同 | 供电绑定、核心板和载板节点启用、DDR 与 eMMC 实测、显示及外设 |

当前 `./build.sh show full --board RK3576-yr7635` 在取源前因 rkrobot-yolo 不兼容而失败。即使只解除这一项，仍有其他模块与硬件条件。保留 full-yr7635 和 full-common。不得通过更名、修改机型白名单或减少包来绕过验收。

1. 分别审查候选组件的公开可获取性与使用条件。确认后更新固定版本，验证两种 SoC 的应用单包，并按 H8 接入 CSI。继续保留无权重、无自动启动。
2. 在独立 BSP 逐组核对电源、时钟和板级资源。分别验证 RK3576 RGA2 与 RK3588S RGA3 的像素结果、DMA-BUF 导入释放和内存限制。软件 ABI 由 [F2](full-convergence.md#rga-放行条件) 单独判定。MiniCore V2 继续独立验收。
3. 满足功能契约后合并 full 配方。三板仅覆盖 board，分别执行 show、plan、经单独授权的整盘和板级验收。以最终配置和交付元数据核验，不按配方名推断能力。

本轮普通主机测试 187 项，164 项通过，23 项缺样本。指定可信包后 186 项通过，只有 test_camera_dependency_graphs 缺少独立 ROS 相机包。两份变更前的开发镜像通过更新后的离线检查，Base 1,616 包、YR7635 1,589 包。它们不含本次新增实现。

### 本地 Git 回撤点

| 仓库 | 基线 | 按批提交 |
| --- | --- | --- |
| RoboForge | 3e0e7ae | 方案 a2ad218，H1 94785af，H2 080d4d0，H3 2e3c1b9，H4 abdb095，H5 9c12db2，H6 eef9d5b，H7 45943f4，H8 051065b |
| bsp-yr7635 | b109ee8 | H9 资源检查 b4e3adc |
| MiniCore V2 | b172274 | 原 BSP 未改动 |
| CamIO 独立副本 | 51c925e | H6 ff05da8，H8 2f7b954 |
| rkrobot-yolo 独立副本 | 6c8e1cf | H7 f0a0b1b |
| rkrobot-llm 独立副本 | 0f25a0e | H7 e721d10 |

先核对各仓库的工作树和索引。需要保留当前分支时，在对应仓库从目标提交另开分支。需要撤销已合并批次时，按依赖逆序使用 git revert。独立仓库须分别操作。版本回撤不改变旧镜像和板上状态。
