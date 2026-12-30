# ARM64 多 SoC 治理与 RK3576 适配

目标是让 CM5 Base 和 MiniCore V2 共享核心板支持，并在没有具体 RK3576 核心板的情况下独立验证芯片软件。使用现有 YAML、kas、Isar、BitBake 和 Debian。只支持 ARM64，当前范围限 Ubuntu Noble 和 Rockchip。保留 [RC.2 基线](rc2-governance.md) 的产品、身份与交付行为。

## 批次与验收

| 批次 | 依赖 | 修改范围与通过条件 |
|---|---|---|
| B1 | RC.2 | CM5 两块载板并列继承。Base 不依赖外部 BSP，MiniCore 保留两种互斥引脚配置 |
| B2 | B1 | 公共内核命名与板级安装分离。两块载板的内核、DTB、引导和镜像布局不变 |
| B3 | B2 | RK3576 独立内核目标。standard 和 rt 分别计划、编译、核对配置，不提供整盘 |
| B4 | B3 | 区分 RK3588 启动链和 RK3576 候选。固定来源与固件摘要，独立验证通用目标 |
| B5 | B3 | 模块与平台兼容性在受管下载前检查。保留单值声明，拒绝不支持的组合 |
| B6 | B5 | RT 抢占和 CPU 隔离独立。CM5 策略不进入 RK3576 |
| B7 | B5 | 驱动按已验证实现选择。分别验证 MPP、RGA、GPU、NPU、相机包与运行时兼容性 |
| B8 | B1–B7 | 核对来源、交付与离线验证。公开回归不依赖 MiniCore 或受限 SDK |

每批先运行 ./build.sh test 并核对跳过项。产品或层变化串行执行 show、plan。单包编译、整盘、实板和时序分别记录。整盘及板测另行授权。保持独立 BSP 仓库不变。硬件资料到位后再定义实际核心板、DDR、PMIC、载板 DTS、外设和 IRQ。

## 分层与驱动选择

- 平台。共用 [Rockchip 层](../kas/rockchip.yml) 和 [内核默认值](../layers/meta-roboforge-rockchip/conf/machine/include/rockchip-common.inc)。内核发行名使用族名和抢占模式，驱动补丁按已验证的族启用。只有完整机器引用 rockchip-board.inc 并选择 DTB、引导和介质。
- SoC。族或芯片 include 声明实现和模型目标。RK3588S 目前使用 Panthor、RKNPU2、ISP30、MPP 和 RGA。驱动 recipe 管版本、补丁、内核 ABI 和可用机器。能力相同且验证通过时复用同一实现。仅版本差异用对应 recipe 与机器选择，API 或内核依赖明显分叉时才拆包。禁止按代际推断可用核数、模型兼容性或 CPU 亲和性。
- 核心板与载板。CM5 共享串口、启动策略、核心板 DTS 和当前的 CPU 隔离策略。Base 和 MiniCore V2 分别提供载板 DTS。MiniCore 固定独立 BSP，I2C5 与 UART1 互斥。传感器、IQ 文件和板上接线由载板决定。新增核心板时重新核实 DDR、供电和启动介质。
- 产品与模块。产品选择需要的功能。模块清单的 machine 支持单个名称或非空列表，按机器、核心板、芯片或族精确匹配。prepare 和 show 共用下载前检查，BitBake 继续约束具体 recipe。新增声明时同步检查 YAML 与 MACHINEOVERRIDES。避免为每个驱动复制 SoC 到版本的映射。
- 交付。新磁盘记录包含族、芯片、核心板、载板变体、内核模式和模型目标。来源另记 RKBin 及固定的外部 BSP 提交。离线校验只接受已登记的 CM5 载板，依据已知 DTB、实际启动项和内核配置核对声明。旧交付允许整组新字段缺省。

## RK3576 验证入口

[通用目标](../config/boards/rk3576-soc.yml) 仅用于内核包。允许 standard 和 rt，CPU 策略限 shared。内核包保留安装时的 DTB 依赖，后续由实际载板提供匹配包。无硬件配置时不提供 rootfs、DTB、整盘或可部署引导。默认不开放加速栈、相机、模型或隔离策略。内核 defconfig 中存在某个驱动也不足以证明用户态可用。

```sh
./build.sh test
./build.sh fixture show rk3576-standard
./build.sh fixture plan rk3576-standard
./build.sh fixture show rk3576-rt
./build.sh fixture plan rk3576-rt
./build.sh fixture show rk3576-standard u-boot-rockchip
./build.sh fixture plan rk3576-standard u-boot-rockchip
```

单包验证使用独立工作区。将 [standard](../tests/fixtures/recipes/rk3576-standard.yml) 或 [rt](../tests/fixtures/recipes/rk3576-rt.yml) 的内容写入新的 config/recipes/local-rk3576-check.yml。执行 `./build.sh build local-rk3576-check linux-rockchip`。检查 Debian 包名、内核发行名、模块目录、PREEMPT_RT 和 Rockchip 基础配置。切换模式前保全先前结果。

[引导候选](../layers/meta-roboforge-rockchip/conf/machine/rk3576-soc.conf) 单独计划 [U-Boot 2026.01](https://github.com/u-boot/u-boot/blob/127a42c7257a6ffbbd1575ed1cbaa8f5408a44b3/configs/generic-rk3576_defconfig) 和 [RKBin](https://github.com/rockchip-linux/rkbin/tree/3e288fe814e059dd06833495f845cab04ac20a5c)。DDR v1.13 和 BL31 v1.25 按提交与 Git blob ID 固定。安装时生成 SHA256SUMS，独立 SHA-256 校验值待核。先审查 [上游许可](https://github.com/rockchip-linux/rkbin/blob/3e288fe814e059dd06833495f845cab04ac20a5c/LICENSE)，获得使用授权后再下载和编译。后续用实际核心板资料复核固件、镜像布局与启动链。

## 验收进度

主机测试覆盖目标拒绝、模块兼容、两种抢占模式、CM5 载板互斥和交付字段错配。测试需要显式提供可信包。对本次生成的两个 linux-image 包分别执行以下命令，路径指向具体的 arm64.deb 文件。

```sh
RF_RK3576_DEB="$deb" ./build.sh test --require test_minimal_delivery.RK3576Kernel
```

- 原生回归。完整 tests/native.sh 串行通过 16 个计划，包含可选 MiniCore 两种复用模式、CM5 Base minimal / full、RK3576 两种内核和通用 U-Boot。社区子集可运行 bash tests/native.sh community。
- 内核单包。固定 Linux 提交 008bd5ef4fac29e3bfda2beff9ac4c4e3ef4125c。standard 和 rt 的 linux-rockchip 构建均成功，后者复用缓存。独立检查通过 ARM64 Image 标识、包名、DTB 依赖、抢占模式、基础控制器和模块索引。厂商 defconfig 同时选择 RKNPU 与 RKNPU3，通用片段显式关闭两者。仍编入厂商 Mali Midgard 和 RGA，未验证用户态、ABI 或设备功能。构建日志有厂商源码的 Git 版本查询报错及 headers 包的 shlibs 变量警告，均未中断打包。未验证 headers 用于外部模块编译。
- 待验收。B4 仅通过元数据与计划。B7 验证现有 CM5 的包选择和拒绝错配，尚未重编驱动包。B8 使用合成输入验证交付字段，未生成或验证新磁盘。板级启动、外设、时序、模型和分发授权均待独立核实。

| linux-image 发行名 | 本次 Debian 包 SHA-256 |
|---|---|
| `6.12.69-rf-rk3576-standard` | `85cded5127e0ab102636b0d099d340a003b431e62e253b7e23899796a580d008` |
| `6.12.69-rf-rk3576-rt` | `454963e4e63fc39cb11c08c17d7809649bc8445dbd41801154c073879748b1e2` |

## 本地回撤

B1 至 B8 分批提交。保留当前分支，从干净工作区执行 `git switch -c recovery/rc2 6049eb7` 可回到本轮多 SoC 改造前的 RC.2 源码。返回时执行 `git switch codex/arm64-soc`。共享历史中撤销单批前先核对上表依赖，从后往前撤销。Git 不回撤缓存、私有输入、交付物和独立 BSP。
