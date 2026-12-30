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
- 交付。新磁盘记录包含族、芯片、核心板、载板变体、内核模式和模型目标。来源另记 RKBin 及固定的外部 BSP 提交。离线校验只接受已登记的 CM5 载板与 YR7635 MAIN V20，依据已知 DTB、实际启动项和内核配置核对声明。旧交付允许整组新字段缺省。

## RK3576 验证入口

B1–B8 和 Y1–Y4 为历史基线。现行三板组合、CPU 策略和驱动验收见 [H1–H10](full-hardware.md)。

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

[引导配置](../layers/meta-roboforge-rockchip/conf/machine/include/rk3576-uboot.inc) 复用 [U-Boot 2026.01](https://github.com/u-boot/u-boot/blob/127a42c7257a6ffbbd1575ed1cbaa8f5408a44b3/configs/generic-rk3576_defconfig) 和 [RKBin](https://github.com/rockchip-linux/rkbin/tree/3e288fe814e059dd06833495f845cab04ac20a5c)。DDR v1.13 和 BL31 v1.25 按提交与 SHA-256 固定，构建时校验两个文件。先审查 [上游许可](https://github.com/rockchip-linux/rkbin/blob/3e288fe814e059dd06833495f845cab04ac20a5c/LICENSE)，获得使用授权后再下载和编译。后续用实际核心板资料复核固件、镜像布局与启动链。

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

## Y2 板级单包与固件来源

可选的独立 BSP `meta-yr7635` 为 MAIN V20 选择最小设备树和 eMMC 启动策略。核对 RK3576 standard、RT 两个 DTB 包提供的内核 ABI、安装路径和关键节点。两者 DTB 相同。板级 U-Boot 2026.01 配合 RKBin 单包构建，使用 UART0 M0 和 mmc0。配置与验收步骤随 BSP 的 `docs/y2.md` 维护。共享产品、通用 SoC 的目标范围及 CM5 启动策略保持不变。未进行整盘构建或实板验证。

两种 SoC 共享 [RKBin 配方](../layers/meta-roboforge-rockchip/recipes-bsp/rkbin/rkbin.inc) 和上游仓库。RK3588 保留原 DDR v1.08 和 BL31 v1.34 的 SHA-256，分别从两次历史提交取出，要求镜像保留完整 Git 历史。详见[来源与版本](rockchip.md#source-inputs)。本轮未升级 CM5 固件。

本轮基于 `9fc0763` 的本地修改，使用固定的 kas-isar 镜像 `sha256:48726e0a4f40f98bd7da28410172a9e424f9f7ebea58a59d46f5da95aa5b7842`。主机测试 164 项，144 项通过，20 项因缺少相机、推理、网络、发布包、内核和交付测试输入跳过。两个 RK3576 内核包另行指定后专项检查通过。CM5 Base 的 minimal、full 构建计划分别解析 205、494 项任务。未重编 CM5 U-Boot。

| 单包 | SHA-256 | 解包核对 |
|---|---|---|
| rkbin-rk3588 1.0+rfr2 | `f6a7bcf831acb3657ce309a8ab8f5bb49a0514eea1bf67a70495b36279325262` | 两个载荷逐一匹配旧配方的 SHA-256 |
| rkbin-rk3576 1.0+rfr2 | `d961c589e66026a6e7e9cb449a97faccc0d57113a2cdae653745941b7778bdd0` | 载荷匹配固定提交，板级引导包包含对应 DDR 和三个 BL31 加载段 |

## Y3

YR7635 MAIN V20 通过[板级配置](../config/boards/yr7635-main-v20.yml)和 [kas](../kas/yr7635.yml) 接入[固定版本的公开 BSP](https://github.com/horizon105457/bsp-yr7635/tree/4f1c9021f7bd9d3f90f38e03040567f01e04dd7f)。其 `docs/y3.md` 记录复测步骤、单包摘要和待验项。通用 SoC 继续只提供单包。离线[测试配方](../tests/fixtures/recipes/yr7635-main-v20.yml)不配置登录账户、网络服务或首次扩容。

```bash
./build.sh fixture show yr7635-main-v20
./build.sh fixture plan yr7635-main-v20
```

[合并引导布局](../layers/meta-roboforge-rockchip/wic/rockchip-combined.wks.in)直接将 `u-boot-rockchip.bin` 放在 32 KiB 处。GPT 只列 BOOT 和 ROOTFS，起点沿用 16 MiB 和 272 MiB。保留 MiniCore V2 的内核元包、extlinux、PARTUUID 和内核更新机制。只为 MAIN V20 开放该机型的 DTB 和 eMMC 策略，不向 CM5 引入新默认值。

standard 和 RT 的 Wic 计划各通过 169 项任务，启动元包均已构建并解包核对。使用固定版本 Wic 计算分区，不写磁盘。CM5 Base 的 minimal、full，MiniCore V2 的 cm5-minicore、cm5-robot-rt、cm5-robot-rt-emmc 以及 rk3576-standard 均通过 show 和 plan。主机测试 168 项中通过 148 项，20 项因缺少相机、推理、网络、发布包、内核及交付测试输入跳过。另行指定两个 RK3576 内核包后专项测试通过。未组装根文件系统、生成实际启动菜单、构建整盘或测试实板。

## Y4

YR7635 MAIN V20 的 Linux 6.12.69 standard 完成整盘和离线维护验证。独立 BSP 的 `docs/y4.md` 记录交付摘要、容量测试和测试包边界。当前为无登录账户、无网络的验证配方。未刷写、未接板，启动时间和恢复能力尚未实测。

- 首次构建暴露固定 Isar 的根文件系统处理问题。其 `run_in_chroot` 用标准输入传递脚本，使写入 `machine-id` 的管道失效。目标内[系统配置](../layers/meta-roboforge-products/recipes-core/images/files/configure-system)现在直接写入 Noble 的 `uninitialized` 标记，沿用 Isar 清理 D-Bus 副本。保留原验收条件。修复后重建通过 169 项任务和 `./build.sh verify`，Wic SHA-256 为 `29ac6b7b0f5c2baa1825d59c744e31c546bf32a2948da4bbeefef6f4826a94c9`。
- YR7635 编译默认 `bootdelay=-2`，扫描目标为 mmc0。extlinux 只有一个默认入口，无提示或倒计时。实际 gzip initramfs 为 7,570,591 字节，256 MiB BOOT 扣除保留块可用 164.54 MiB。另写一套同尺寸启动文件和临时 initramfs 后仍有 102.98 MiB。隔离副本以模拟的分区设备号执行 ARM64 包升级、共存与回退，恢复后的菜单逐字节一致。第二版本只用于维护脚本测试。
- [CM5 Base 测试配方](../tests/fixtures/recipes/cm5-robot.yml)和[无桌面控制示例](ros2-modules.md)选择已有的 unattended 策略。只扫描 TF、eMMC。启动策略由测试配方选择。`robot-runtime.yml` 仍要求平台支持 CPU 隔离。共享 minimal、full 继续继承各自的板级策略。
- 主机测试 169 项，通过 149 项。缺少相机、DroneCAN、推理、网络、内核、交付及发布包输入，跳过 20 项。另指定 standard 内核包专项检查通过。cm5-robot、robot-runtime、cm5-vision、yr7635-main-v20、minimal 和 full 的 show、plan 通过。CM5 仅作元数据与计划回归。

## Full

| 产品或测试配方 | 核心板与载板 | 本阶段范围 |
| --- | --- | --- |
| [full](../config/products/full.yml) | CM5 Base、MiniCore V2 或 YR7635 MAIN V20 | 保留 CPU 隔离、GPU、硬件媒体、CamIO、NPU、YOLO 和 LLM 工具。默认不带模型权重 |
| [cm5-minicore](../tests/fixtures/recipes/cm5-minicore.yml) | 同一款 Orange Pi CM5 ＋ MiniCore V2 | 继承 full，更换载板，仅做配置与任务计划回归 |
| [full-yr7635](../config/products/full-yr7635.yml) | YR7635（RK3576）＋ MAIN V20 | 共享 CPU、软件 GStreamer、GNOME 用户空间，沿用当前板级设备树 |

两款 full 从 [minimal](../config/products/minimal.yml) 继承 Linux 6.12 RT、账户、密码认证、构建时登录密钥、首启主机身份、网络管理和扩容策略。
[full-common](../config/overlays/full-common.yml) 复用 development，统一 GNOME/Xorg、ROS 2 Jazzy、DDS、Docker、OpenCV、GStreamer、DroneCAN 和遥测。
单独的 [robot 叠加层](../config/overlays/robot.yml) 用于开发测试，未参与 full 继承链。`cm5-robot` 明确选择 Orange Pi CM5 Base 的无人值守启动。

使用 `./build.sh show full --board RK3576-yr7635` 和 `./build.sh plan full --board RK3576-yr7635` 检查。
离线验收使用 `./build.sh verify IMAGE.wic --product full --board RK3576-yr7635`。
检查 RT 内核、eMMC 引导链、服务、GNOME 会话配置与软件包清单，拒绝混入 CM5 专用包。实板显示、物理联网、CAN、相机和硬件加速需分别验证。

### 2026-12-30 本地验收

两份整盘均由 `./build.sh` 正常导出，退出码为 0。YR7635 从暂停的作业续建。CM5 Base 使用独立工作区，复用了可信下载和任务缓存。
MiniCore V2（BSP `b172274`）的 show 和 533 项计划通过，选中 I2C5 设备树与 unattended 策略，未构建整盘。

| 产品 | 成功任务 | 已安装包 | Wic 字节 | initramfs 字节 | BOOT 可用 KiB（扣除保留块） |
| --- | ---: | ---: | ---: | ---: | ---: |
| full | 494 | 1,616 | 5,175,541,760 | 7,818,544 | 170,000 |
| full-yr7635 | 241 | 1,589 | 5,133,933,568 | 7,716,967 | 168,864 |

两个实际清单有 1,586 个同名包，版本全部相同。YR7635 独有的三个包为内核、DTB 和启动元包。
CM5 Base 另有 30 个包，包含板级启动包、CPU 隔离、无线固件、相机、媒体、推理及其依赖。
两边均为 Linux 6.12.69 RT，extlinux 单入口，`prompt 0`、`timeout 0`。CM5 Base 保留 standard 引导策略，YR7635 使用 eMMC。实际启动耗时未测。

在各自交付目录执行 `sha256sum -c SHA256SUMS`。以下扩展检查会在主机上运行可信镜像内的 ARM64 程序，参数分别指向对应的 Wic 文件。

```sh
./build.sh verify "$CM5_WIC" --product full --mdns robot --robot robot --inference
./build.sh verify "$YR_WIC" --product full-yr7635 --mdns robot --robot robot
```

- 两边通过 GPT、引导文件、initramfs、文件系统、清单、GNOME 会话、SSH 策略、首启身份、容器内核配置和服务检查。QEMU 下通过 ARM64 Netplan、C++ rclcpp 与 OpenCV、Python rclpy 与 Cyclone DDS、cv_bridge 图像往返。
- CM5 Base 额外通过 CPU 隔离、固件和媒体插件检查。GStreamer 软件管线到达 EOS。仿真中 MPP 无法识别真实 SoC 和分配器。YOLO、LLM 工具未附带权重。未运行硬件编解码或模型推理。
- 主机测试使用两次构建的可信包后 173 项中通过 169 项，跳过独立 ROS 相机包依赖图和三项 minimal 交付测试。未刷写、未接板。图形输出、物理网络、Docker 实际启动及实时性能待测。Y4 内核升级演练仅覆盖 standard。

源码基于集成仓库 `9fc0763` 和本地 YR7635 BSP `112fd5e`，两者均含未提交更改。构建快照不含 Git 元数据，交付记录中的 `integration` 和 `dirty` 为空。
本次使用 Isar `d8a42c3`、Linux `008bd5e`、RKBin `3e288fe`，U-Boot 分别为 CM5 `6266414` 和 YR7635 `127a42c`。完整输入版本、构建器摘要及配置摘要见各自的 `delivery.json`。这些结果只覆盖本地快照，公开冷构建还需固定源码后复验。

| 产品 | Wic SHA-256 |
| --- | --- |
| full | `fff9555fbffeec9fc5ce277539826f9ec6bdaa2ddef01ea601fdddbfeff0654c` |
| full-yr7635 | `39a8e93ad9f99065fffe40a4af780a71daec92eec89d8652b5c9b7f54171133b` |

## 本地回撤

B1 至 B8 分批提交。保留当前分支，从干净工作区执行 `git switch -c recovery/rc2 6049eb7` 可回到本轮多 SoC 改造前的 RC.2 源码。返回时执行 `git switch codex/arm64-soc`。共享历史中撤销单批前先核对上表依赖，从后往前撤销。Git 不回撤缓存、私有输入、交付物和独立 BSP。
