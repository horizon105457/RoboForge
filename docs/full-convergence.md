# 三板共用 Full 的收尾计划

本计划承接 [H1–H10](full-hardware.md)，主仓起点为 `fbdd01a`。目标是在
`RK3588s-opiCM5-base`、`RK3588s-opiCM5-minicoreV2` 和 `RK3576-yr7635`
上使用同一份 [full.yml](../config/products/full.yml)。显式 `--board` 只覆盖合并后的
`board`，产物仍名为 full。禁止按配方名分支或按板静默减包。

保留隔离 CPU、[Mesa](desktop.md#gpu)、硬件媒体、NPU、完整 CamIO、YOLO、LLM、
GNOME 和 ROS 2。默认无模型权重，推理服务不自动启动。复用 SoC 的 RF_ISP、
RF_GPU_DRIVER、RF_MODEL_PLATFORM 和 RF_NPU_CORES。产品选功能，组件维护包与 ABI，
BSP 负责供电、连线和具体模组 IQ。保留 full-yr7635 供开发，直到 F10。

## 执行顺序和验收

| 批次 | 依赖 | 修改范围与通过条件 |
| --- | --- | --- |
| F1 P0 | H6–H8 | 在隔离工作区选定三个独立候选，分别对两种 SoC 构建 CamIO 通用包、YOLO、LLM，检查 ARM64 包、运行依赖、转换目标与核数。此步不要求 CSI 和 RGA 插件已能安装 |
| F2 P0 | F1 的 CamIO | 对照内核与插件的 ioctl、结构体、核心选择、格式、步长、地址与 DMA-BUF 生命周期。分开记录二进制接口和硬件能力。只在证据充分时调整内核元包和插件的版本依赖。验证正确组合可解依赖、错误组合拒绝 |
| F3 P0 | F1、F2 | 沿用 camio.inc 接入 ISP39。产品只选 rk-camio-full，ISP30/39 分别提供对应 CSI、AIQ 和公共组件。两平台单包及依赖闭合，错误 ISP 组合拒绝。F2 未通过时可独立验证 CSI |
| F4 P0 | F1–F3 | 核查候选版本可获取性和使用条件，更新模块注册表和兼容范围。三板执行同一 full 的 show、plan。独立候选演练不算公开固定版本验收 |
| F5 P0 | F4 的包集合 | 按交付声明、实际安装清单、SoC 与 DTB 验证。接受合法依赖闭包，拒绝少包、混装、错平台和误启用。回归旧交付。可先用样本测试 |
| F6 P0 | 可并行 | 核对构建分区可用量、磁盘保护和需保留的缓存及交付。预留 80 GiB 为规划目标。先列可恢复的清理对象，逐项确认后再回收。不得下调保护阈值 |
| F7 P0 | F4–F6、验证 RGA 时前置 F8 对应部分 | 各板分别取得整盘授权后串行构建。核验 Wic、BOOT、initramfs、包清单、身份与元数据。记录摘要，各板独立留证 |
| F8 P1 | H9、板级资料 | 在独立 BSP 分组复核电源、时钟、OPP、IOMMU 和外设连线。按证据启用计算、媒体、显示与传感器。离线核对 DTB，驱动绑定另待实板 |
| F9 P1 | F7、F8 | 单独授权后逐板验证启动、渲染、编解码、RGA、CSI、真实模型、温度与控制线程延迟。保留失败与未测项，MiniCore 独立记录 |
| F10 P1 | F7、对应功能验收 | 移除过渡产品及过时引用，保留共用配置与旧交付读取。复测三板 full 和 minimal，核对输出标识和板型覆盖等价性 |

## 工作约定

每批使用独立 Git 回撤点，记录来源、测试、审查和缺口。执行 `./build.sh test`，
涉及产品和层时逐项运行 `./build.sh show full --board BOARD` 和对应的 plan。
用根入口指定单包目标，原生任务串行执行。对未发布版本使用独立快照和隔离缓存，
不得将其写入公共固定版本。没有对应授权时停在整盘、上板、推送及清理之前。
某一批有阻塞时可以先做后续独立检查，不越过其验收条件。

## RGA 放行条件

1. **F2 软件接口**。只对复核过的内核、补丁和配置声明 `rockchip-rga-abi (= 1.3.13)`。
   该版本对应内核 ioctl。比较 ARM64 请求布局、版本、格式、核心选择及 DMA-BUF 生命周期。
   RK3576 首批限定 Linux 6.12.69 RT、`008bd5ef`、含 0008 的 r11，核对实际包的
   MULTI_RGA、DMA_SHARED_BUFFER、ROCKCHIP_IOMMU。standard 另验。保留 CM5 现有条件。
2. **F2–F5 软件集成**。元包约束已验证的内核，RK3576 拒绝低于 0.6.8 的插件。
   用真实包验证 APT 可解依赖，分别拒绝旧内核、缺失或错误的 ABI、旧插件和 ISP 混装。
   plan 只验证任务图。允许用隔离候选验证，公共注册表仍要求固定源码可获取。
   F7 才验证实际安装清单。验证镜像不依赖实板结论。
3. **F8、F9 硬件验收**。用于实测的镜像生成前，独立复核 RGA2 电源域、时钟、
   复位、中断与 IOMMU，检查两颗核心及对应 MMU 的 DTB 状态，其他外设独立推进。
   上板检查驱动绑定、普通用户访问 /dev/rga、核心调度、YUY2、连续和分离 NV12 的
   步长、裁剪缩放与参考像素，覆盖不同分配器和地址限制、同步、反复导入释放、
   异常退出与长时间负载。逐板记录错误、泄漏与性能，实测前不声明硬件加速可用。

## 构建空间治理

| 步骤 | 范围与通过条件 |
| --- | --- |
| S1 | 对照原路径、回收站元数据和摘要逐项核对六个历史生成目录及 267 份留存文件 |
| S2 | 优先盘点历史 tmp/work 和 tmp/deploy/bootstrap。按 inode 计算联合独占块，排查硬链接、嵌套 Git、alternates、未提交修改和不可读路径，存疑项保留 |
| S3 | 在私有目录归档必要的包、任务记录和来源清单。复核摘要及恢复能力，保留唯一源码、交付和回归样本。禁止复制站点配置和凭据 |
| S4 | 另列确切目标、预计净收益及保留项，单独获准后才清理。以文件系统可用空间的实测变化核算收益 |
| S5 | 串行构建，每板前后记录 df、inode、峰值与交付占用。复用下载、sstate 和编译缓存，按实测调整下次预算 |

F7 规划至少 80 GiB 可用，目标 95–100 GiB。包含构建、Wic、导出和验证临时占用，
保留 [原生保护](../kas/base.yml) 的 20 GiB 停派和 10 GiB 中止阈值。
初查可用约 22 GiB，六个回收对象约 13 GiB，历史 work 与 bootstrap 联合约 61 GiB。
这些估算不代表可删除量。归档占用和仍被引用的块均需扣除。

## F1 结果

从 `fced5cd` 生成两份隔离快照。仅在快照的模块注册表中选用 CamIO
`2f7b954`、YOLO `f0a0b1b`、LLM `e721d10` 的本地 Git 镜像，限定两种 SoC。
CamIO 显式选通用包、预览、SCAM 和开发头，与 H6 用例一致。这是 F1 的单包测试，
没有将临时配置作为正式 Full。未改共享缓存、公共版本或原 src 工作区。

- YR7635、CM5 Base 的 show 和 plan 分别通过 443、456 项任务。依次指定
  rk-camio、rkrobot-yolo、rkrobot-llm 构建，两边均成功。CM5 复用相同签名的
  Isar sstate。两边各 17 个 deb 的 SHA-256 清单相同，不需要按 SoC 复制应用工程。
- 对每组实际包运行 CameraPackages.test_generic_dependencies 和 InferenceTests，
  各 3 项通过。设置 RF_CAMERA_DEBS、RF_INFERENCE_DEBS、RF_INFERENCE_CAMERA_DEBS
  为对应部署目录，RF_ARM64_DEPS 为 Noble ARM64 依赖目录，RF_INFERENCE_PLATFORM
  分别为 rk3576 和 rk3588。未设 RF_INFERENCE_WORKTREE，QEMU 运行 deb 内的程序。
  两个 host/test_convert.py 共 9 项通过。主机 188 项，165 项通过，23 项缺可选样本。
- F1 通过。两种平台分别解析为双核和三核。候选沿用了原包版本，发布前应递增
  Debian 版本，避免同版本不同内容。保留无权重、服务禁用和错误目标拒绝。
  此阶段不覆盖硬件加速、权重转换、完整 CSI 依赖或整盘安装。

## F2 软件接口与元包

- 两个内核工作树的 rga3/include/rga.h 一致。内核 `008bd5ef` 与
  rockchip-rga-ioctl-dev 1.8.0 的 AArch64 探针分别在 QEMU 中运行。对齐字段名
  buffers/buffers_ptr 和 memory_info/memory_parm 后，48 项比对相同。包含四条命令、
  请求、导入对象、缓冲池与版本结构的大小（504、288、16、28 字节），以及插件
  读写字段的偏移和宽度。CamIO `b59b990` 将关键值固定在布局测试中。
- 双方格式值 NV12 为 0x0a、YUY2 为 0x1c，线性布局为 1。候选核心掩码为零。
  ARM64 相机测试以 H 系列已有媒体包补齐 GStreamer 依赖后通过，覆盖连续与分离
  NV12、YUY2、步长和错误布局。内核补丁 0008 按会话管理导入和回滚。
  内核 rga_policy.c 的 4 GiB 限制有 MMU 类型条件，不能从内存容量推断是否触发。
- 从实际元包提取 Provides 和插件的版本依赖，在隔离的 dpkg 状态目录验证。
  CM5 满足 1.3.13，YR7635 旧 r2 元包未提供，错误版本 1.3.12 也被拒绝。原生查询和
  full-yr7635 计划通过，主机 165 项通过，23 项缺可选样本。
- **复核结论**。RK3576 RT r11 的软件接口满足 F2，允许元包声明版本。先补验软件包
  依赖，再构建验证镜像。双核调度、像素、地址和实际缓冲区管理留到 F9。

复测使用 `./build.sh show full-yr7635 linux-rockchip-meta` 与 standard 的
`./build.sh fixture show yr7635-main-v20 linux-rockchip-meta`。RT 声明 1.3.13，
standard 仅提供 roboforge-board-boot。两种产品 full-yr7635 和 CM5 full 的计划
分别通过 241、494 项任务。隔离候选中使用
`./build.sh build full --board RK3576-yr7635 linux-rockchip-meta`，
因停派中断后原命令续跑，57 项完成。核对实际 r3 元包依赖精确锁定 r11，
Breaks 拒绝低于 0.6.8 的插件。r11 包的三项所需配置均为内建。更新内核修订时
须同步复核依赖并递增元包版本。主机 191 项中通过 168 项，缺 23 项可选样本。

## F3 相机包

[ISP39 配方](../layers/meta-roboforge-camera/recipes-camera/integration/rk-camio-csi-isp39_0.1.bb)
复用 camio.inc，限定 rk3576 与 isp39。在隔离快照中，CamIO `3548d40` 提供
0.6.8、ISP39 0.1+r2 和对应的 rk-camio-full。ISP30 保持 0.1+r13。
ISP39 的 Full 元包要求通用包至少 0.6.8，防止混入指定 RGA3 核心的旧版本。
两个平台的同名元包须随各自的部署目录交付，禁止合并到同一 APT 包集合。

两个 CSI 目标均通过 95 项原生任务。构建中磁盘保护暂停派发，临时空间释放后
从已完成任务续跑，未调低保护阈值。每平台 9 个相机包通过组件 check-debs.sh、
CameraPackages 的 test_camera_payloads、test_camio_dependencies、test_generic_dependencies。
另验证 ISP39Packages 的 AIQ 头文件与运行库。复测时 RF_CAMERA_DEBS 只传入一个平台的目录。
公共输入回归为两块 CM5 的 full 和 YR7635 通用相机用例，分别通过 494、533、
419 项计划。主机 165 项通过，23 项缺可选样本。

本批确认 CSI 及元包可构建。共享版本尚不含 ISP39 包装，公开 full 继续在取源前拒绝
YR7635。传感器、IQ、3A 和实际取流未验收。

F2 修订后，复核两套九包及 ISP39 运行库，摘要与原样本一致。用 1,725 个本地
Noble arm64/all 包建立只读索引，每次只加入对应平台的内核、DTB、元包、相机、
AIQ、GStreamer Rockchip、MPP 和 RGA 包。指定空 dpkg 状态、独立源和 lists，
用 `apt-get --simulate --no-download --no-install-recommends install rk-camio-full 内核元包名`
分别解出 379 包。CM5 Base 选 ISP30，YR7635 选 ISP39。两平台移除 ABI 或改为
1.3.12 均拒绝。YR7635 换入旧 r9 内核也被拒绝，单独选择模拟 0.6.7 的插件时命中
Breaks。负例只修改隔离索引或换用旧单包。范围限于上述依赖，未安装完整 Full。

## F4 候选联调

仅在隔离注册表中更换三个固定源和支持的机器族，恢复 camio 的 rk-camio-full。
使用同一份未经修改的 full.yml、同一份候选注册表和三个 `--board` 值，分别通过
CM5 Base 494、MiniCore V2 533 和 YR7635 481 项计划。三者均含 CPU 隔离、GPU、
硬件媒体、NPU、完整 CamIO、YOLO、LLM 和桌面，均不含权重。只有 MiniCore
选择 OV13855 IQ，只有 CM5 使用 CSF 固件。

| 独立仓库 | 本地候选 | 联调包版本 |
| --- | --- | --- |
| CamIO | `3548d40` | 0.6.8，ISP30 0.1+r13，ISP39 0.1+r2 |
| rkrobot-yolo | `67a6666` | 0.2.6 |
| rkrobot-llm | `aaeb66f` | 1.1.3 |

YOLO 和 LLM 升版后两组 ARM64 单包均通过，按 F1 方法各复测 3 项，两个转换器
9 项通过。构建计划不运行根文件系统的 APT 安装，无法验证 RGA 的版本依赖。
F2 修订后，在同一候选注册表复测三板 show、plan，任务数保持 494、533、481。
两块 CM5 仍为 ISP30、Panthor、三核 NPU，YR7635 为 ISP39、Panfrost、双核 NPU。
隔离快照仅将内核提交改为未审核值后，YR7635 RT 不再声明 ABI，复测后已恢复。
三份候选只在本地，未推送。待上游可获取性确认后再切换
[模块注册表](../config/modules.yml)，同步更新当前预期拒绝的测试。
不把本地镜像路径或本地提交写入共享构建输入。

### F4 发布前复核

以主仓 `b2c20eb`、MiniCore V2 BSP `b172274`、YR7635 BSP `4f1c902`
及上表三个组件为一组。六个仓库分别从独立 Git 包恢复，逐一比对完整提交号，
执行包摘要校验及 `git fsck --strict --full`。未从原工作区复制站点文件或下载缓存。
通过 Git 包恢复 MiniCore 时保留 [kas 指定的 origin](../kas/minicore.yml)，
否则 kas 在设置仓库 URL 时会失败。

在恢复的主仓用原注册表运行 `prepare minimal` 和 `prepare full`。四个公开 deb
的 SHA-256 均匹配。三个应用仓库匿名可见的 main 仍指向原固定版本。
通过 Git 祖先关系检查，CamIO、YOLO、LLM 候选分别在对应版本上增加 4、2、2 个提交。
第二份隔离副本只切换三个应用的来源、兼容范围和对应测试，沿用两份产品文件。
以下均为 `show` 及 `plan` 的结果，数字为任务数。

| 板型 | 两组 minimal | 原注册表 full | 本地候选 full |
| --- | ---: | ---: | ---: |
| RK3588s-opiCM5-base | 205 | 494 | 494 |
| RK3588s-opiCM5-minicoreV2 | 231 | 533 | 533 |
| RK3576-yr7635 | 205 | 取源前拒绝 | 481 |

对照五个原本可用的组合，各组合切换前后请求的根文件系统包集合不变。
三板候选 Full 均选中同一组应用提交、
GNOME、硬件媒体和 CPU 6–7 隔离，使用构建期登录密钥、首启主机身份并开启密码认证。
只有 MiniCore 选择 OV13855 IQ。YR7635 保持两路 CSI 关闭。
三板 RT 内核元包均声明 `rockchip-rga-abi (= 1.3.13)`。从内部归档再次恢复后，
YR7635 选中 r13 设备树，Full 计划仍为 481 项。

复核两平台各 21 份单包的摘要。原注册表和候选副本使用同一组可信样本测试，
各通过 191 项，缺少可选 ROS 相机包的依赖图测试各跳过 1 项。
样本测试不覆盖最终安装清单、整盘启动或硬件功能。

公开切换前仍需逐一确认以下条件。

1. 三个应用的正式提交均可从匿名获取的目标分支到达。按实际提交更新注册表，
   复核版本和兼容范围。保留不兼容模块取源前拒绝的测试，补测 YR7635 的
   `full --board` 及 `init-local`。
2. MiniCore 的固定仓库仍需访问权限。YR7635 目前只有本地 BSP，需提供可获取的
   固定版本。两板的本地预置仓库都不能证明匿名克隆可用。
3. 在无预置 BSP、站点配置及共享缓存的新工作区复测公开范围内的组合。
   分开记录受限板型。再按 F7 检查真实镜像，保留 F9 实板验收。

### F4 公开取源

上表三个应用已分别发布至各自的 main，以完整提交号固定。两个 BSP 分别使用
[MiniCore V2](../kas/minicore.yml) 和 [YR7635](../kas/yr7635.yml) 的公开仓库。
五个仓库均从匿名克隆复核了 HEAD 和 Git 对象完整性。保留原私有开发仓。
使用新的工作区，避免 kas 改写本地开发仓的 origin。

在空缓存副本中准备 Full，kas 从公开地址检出两个 BSP。三板 Full 按上表顺序
分别通过 494、533、481 项计划。保留过渡配方的 init-local 测试，另验
`full --board RK3576-yr7635` 的继承与板型选择。安装结果由 F7 验收。

## F5 离线验收

[验收脚本](../tests/verify_sdmmc.py)根据安装清单、交付声明和板型判定。
允许声明的 YOLO 和 LLM，要求对应运行库和 NPU 权限。rk-camio-full 可带入
运行依赖，不能隐式带入开发包。检查单一 CSI 与同版元包、对应的 AIQ 6.33.0、
通用相机组件和 RK3576 的自动选核插件。RGA 的版本声明必须来自当前板型、
内核系列与 profile 对应的已安装内核元包。保持现有板级 DTB 约束。

新增的三个测试覆盖缺包、错版、ISP 混装、错误内核提供包和未声明程序。
旧 YR7635 r2 元包缺少 ABI，验收按预期拒绝。F2 修订后，以两组 APT 解出的
379 个 control 记录分别模拟已安装状态，验证真实元包及相机依赖，两边均通过。
替换为 1.3.12 或 1.3.14 均拒绝。YR7635 Full 还核对实际内核包版本，
RGA 运行时检查三项内建配置。逐项移除配置或混入 r9 内核的回归通过。
这些检查未运行目标包的安装脚本。

两份历史开发镜像的基础 verify 通过，分别核对 CM5 Base
1,616 包和 YR7635 1,589 包。后者未选加速功能，不是新 Full 的安装证据。

主机测试 191 项，168 项通过，23 项缺可选样本。此前用本地可信包样本复测后
190 项通过，唯一跳过的是缺少独立 ROS 相机包的 test_camera_dependency_graphs。

## F6 空间与回收

- S1 对照六个旧生成目录的原路径，双向核对 267 个 SHA-256，包含 19 个 deb、
  231 份任务日志。9 处 Git 的提交可在保留缓存找到。此后回收站六个原条目已不在，
  本轮未执行删除。留存副本另存为私有归档并用 tar 比对。
- S2 核查 25 组历史 work 和 bootstrap，合计独占约 61.50 GiB。81 个 Git 的提交
  均在保留镜像中，36 个干净、16 个未检出、29 个含修改。27 处不可读路径保留。
- S3 归档 485 个改动条目，恢复比对通过。一个绝对链接另存 Isar 对应补丁，
  保留原工作区。另存 2,369 条任务文件索引，复核 86 个启动相关包和 7 份 Wic
  的摘要，原包、镜像及日志保持原位。仅校验字节，未把历史镜像作为构建输入。
- S4 经逐项授权，按原清单回收 11 个历史内核目录和 24 对 host
  bootstrap 硬链接。嵌套 Git 触发拒绝后，复核清单摘要、11 个固定提交与 146 项
  归档差异，经再次授权才重试。59 项原路径均已移出且可在回收站定位，
  再次比对 11 个 HEAD 和 146 份文件均一致。两份归档、86 个启动相关包和
  7 份 Wic 的留存摘要均复核通过。
- S5 两组原路径的独占块分别约 13.33 和 17.19 GiB。回收后 24 对 bootstrap
  内容逐对相同，但已变成 48 个独立文件。回收前后可用空间约从 52.6 降至
  29.3 GiB，未清空回收站。以后要为跨挂载点复制和硬链接拆分预留额外空间，
  以实际 df 决定下一步。未达到 F7 规划余量，原生单包继续串行。

### F6 构建前复测

重新校验留存归档、启动包、历史镜像和源码差异，按实际独占块复核旧生成文件与
可重建的 sstate。处理后同一 ext4 分区的可用量由 25.98 GiB 增至 95.86 GiB。
这是首轮前的观测值。每轮仍以实际可用量判断，保留 20 / 10 GiB 原生保护。

## F8 资源复核与 RGA2 设备树

在独立 YR7635 BSP `b4e3adc` 上用 tests/check-dtb.py 复核保留的 standard 和 RT
r7 单包。两份 DTB 的 SHA-256 均为
`1d83a621bfd01ca32860ab815ccc1e67568070ce456ebd79614f2107a45fe485`。
两路中断、六组 IOMMU、MPP 服务和调试串口、eMMC 的既有约束均通过。

| 资源 | DTB 中 OPP 的目标电压 | RK806 候选电源的配置范围 | r7 基线 |
| --- | --- | --- | --- |
| GPU | 14 项，712500–875000 µV | vdd_gpu_s0，550000–900000 µV | Panfrost 的通用 Bifrost 路径选用 mali，节点缺 mali-supply |
| NPU | 16 项，725000–875000 µV | vdd_npu_s0，550000–950000 µV | RKNPU 查询 rknpu 和 mem 两路可选供电，节点均未声明 |

表中统计所有含 opp-hz 的子节点，取 opp-microvolt 首值。电压范围重合不能确认
实际接线和调压策略。供电与编解码的后续复核见下表。
显示与 CSI 的后续核对见文末。

独立 bsp-yr7635 的本地提交 `f9308b2` 在核心板 DTSI 启用两个 RGA2 及其 MMU。
使用固定内核提供的 VPU 电源域、共享 IRQ 和时钟，驱动执行寄存器软复位。
两种抢占模式分别构建 linux-dtb-rockchip r8，各 32 项任务通过。DTB SHA-256 均为
`d38b6242c6cd6fcafa28bbec6a1c619111759f44e8179b59ebd138de047f9358`。
反编译与 r7 比较仅上述四个 status 变化。详细检查见该 BSP 的 docs/y2.md 和
tests/check-dtb.py。隔离候选的 YR7635 full 仍通过 481 项计划，选中 r8，
更换为新 DTB 包后的 APT 正反例均符合预期。

r8 阶段的镜像验收按实际安装的 rk-camio-rga 检查两个核心及其 IOMMU 的状态和绑定。
在 r7、r8 上分别验证无插件的旧交付兼容路径，带插件仅 r8 通过。
逐个禁用四个节点、交叉连接 MMU 均拒绝。这里直接使用单包内的 DTB 和测试清单。
扩展测试初次缺少相机源码包索引，补齐与二进制包配套的 isar-source 目录后复测，
191 项中通过 190 项，仅缺独立 ROS 相机包的依赖图。尚未验证设备绑定与图像处理。
F7、F9 未执行，F10 保留过渡入口。

## F8 GPU、NPU 与编解码分批复测

下表记录 r8 之后的本地 BSP 变更。每批分别构建 standard 与 RT 的 linux-dtb-rockchip，
检查 /boot 与 /usr/lib 的 DTB 副本、依赖资源及旧配置拒绝路径。两种内核共用同一
板级描述。选择用户态组件仍按产品配置，验收时按实际声明和安装清单检查对应设备。

| BSP 提交 | 版本 | 离线结果 | 实板待验 |
| --- | --- | --- | --- |
| a56a4f0 | r9 | 两种 DTB 各 32 项任务通过，摘要前缀 71c61d94493e14b2。GPU 连接 RK806 DCDC5，修正 Panfrost IRQ 名称和时钟。拒绝 r8、关节点、错供电或旧 IRQ 名的 GPU 交付 | 电源、门控、实际频率、离屏渲染与恢复 |
| 813c1a5 | r10 | 两种 DTB 各 32 项任务通过，摘要前缀 2d2549ff037b72c7。双核 RKNPU 连接 DCDC2 和专用 IOMMU。保留 Rockchip 分档和单路供电，拒绝旧 DTB、错误供电及错接或禁用的 MMU | OTP 分档、双核调度、实际模型与温升 |
| 9dbe4c8 | r11 | 两种 DTB 各 32 项任务通过，摘要前缀 2aedc46cae359f1b。启用 MPP、编码 CCU、两个编码核心、一个解码器及三个 IOMMU。仅八项 status 变化 | 普通用户访问、H.264 和 H.265 编解码、并行负载与恢复 |

复核厂家 Debian、Buildroot 的镜像摘要与 boot FIT 默认设备树。两者均为 GPU 接
DCDC5、NPU 接 DCDC2，NPU 无 mem-supply，八个视频节点均已启用。详见独立 BSP
的 docs/y2.md。GPU 沿用 198 MHz 时钟请求，通用 Panfrost 无法直接使用带两级
筛选的厂商 OPP，首版关闭动态调频。电压、实际频率和温升待测。

r11 按 MPP 运行库检查内核服务、RKVENC2、RKVDEC2、IOMMU 及 DTB 绑定，按 RGA
运行库或 CamIO 插件检查两个 RGA2。用真实单包 DTB 和模拟清单验证，拒绝 r10、
逐个关闭视频节点以及错接 IOMMU、服务或 CCU 的样本。可信镜像的 --vision 和
--inference 复用已有离线检查，YR7635 必须包含硬件媒体桥，按本板节点核验。
本轮没有运行镜像中的程序。QEMU 加载插件不能证明硬件工作。

隔离候选 full 计划 481 项通过，选中 r11。full-yr7635 计划 241 项、yr7635-media
计划 382 项通过。使用 r11 RT DTB 的 CamIO 和内核 APT 模拟选中 379 个包，错误或
缺失 ABI、旧内核和旧插件四个反例均被拒绝。公开版本仍受 F4 限制。

## F8 Full 媒体访问

两平台 CamIO 0.6.8 候选和 CM5 0.6.7 样本的 librkrobot-camera-api3 已携带
相同的 70-rkrobot-media.rules。MPP 和 RGA 运行库沿用原配方，避免多包重复管理
相同节点。离线验收在安装 rk-camio-full 时检查规则。仅允许 mpp_class 下的
mpp_service、misc 下的 rga 和 dma_heap 下的 system、system-uncached 四个匹配，
均为 video 组、0660。缺项、错误组、放宽模式或通配符均拒绝。内核检查同时排除
与 Mesa 路径冲突的 MALI_BIFROST 驱动。

未带相机 API 的独立媒体组合不能据此推断具备访问权限。实板仍需检查设备创建、
最终生效的 udev 权限、服务账号组和普通用户访问，分别验证 MPP、RGA 与 DMA-BUF。

默认主机测试通过 169 项，23 项缺可选样本。补入可信单包后通过 191 项，
跳过的 ROS 相机依赖图用历史 0.2.0 包的控制信息与文件目录单独复测通过。
未执行历史 ROS 包中的代码。仅在隔离工作区试建的 MPP 与 RGA r2 重复了
CamIO 规则，已撤回配方试改，未采用试验包。上述 APT 模拟与主机回归使用原版媒体包。

## F8 MAIN V20 显示

独立 BSP `80135d4` 的 r12 只在 MAIN V20 打开 VP0 至 J5600 的 HDMI 通路。
两份厂家固件和 V20 原理图、CON35 与底板网络表的差异见 BSP 的 docs/hardware.md。
Linux 6.12 使用 HDPTX 和 HDMI QP 的原生 GPIO 切换。未选择 DSI 面板或 eDP 装配。

- RT、standard 的 linux-dtb-rockchip 计划与构建各 32 项通过。standard 首次调用中断，
  同输入续跑复用全部任务，重新提取及检查了产物。两份 DTB SHA-256 均为
  `07c977d2ec2de9aa4cb8e9b5e58b0fe9cc71bd49ddf5561a7dc916693671f0ec`。
- 在两份单包的 DTB 和内核配置上单独检查供电、路由、PHY 与驱动。要求 HDMI 时
  拒绝 r11、关节点、错供电、错端点、错开关与缺少驱动的样本。旧软件桌面保留
  原检查范围。RT 内核 r11 通过包级检查。留存的 standard 内核 r10 有 HDMI 支持，
  缺少 Panfrost，未通过完整内核检查。DTB r12 与内核包版本独立，未重编内核。
- full-yr7635 计划 241 项通过，隔离候选 full 计划 481 项通过，均选中 DTB r12。
  RT 的 CamIO 和内核 APT 模拟选择 379 包，四个反例均拒绝。主机 169 项通过，
  跳过 23 项可选样本。待实板核验见[桌面文档](desktop.md)。

## F8 MAIN V20 相机

独立 BSP `4f1c902` 的 r13 保留 HDMI，按 V20 的两份网络表将 J21 改到 I2C9 M1。
J16 已是 I2C6 M0。仅设置引脚引用，两个总线和采集通路均关闭。未选实装模组，
不创建传感器节点，不引入相机 IQ，不改相机服务或启动顺序。详见 BSP 的
docs/hardware.md。默认固件中 CSI 链路的双向端点已单独追踪。

| 接口 | 固件中的候选 | 选型前的关键问题 |
| --- | --- | --- |
| J16 | Debian 的 IMX415，经 DCPHY0、CIF0、ISP vir0。Buildroot 未开 | 厂家 DTB 地址 0x37，固定源码示例 0x1a。6.12 驱动未直接管理独立 PDN |
| J21 | Debian 的 OV13850 和 GC05A2，Buildroot 的 IMX415。经 DPHY3、CIF3、ISP vir2 | 共用时钟、复位和供电，须选单个模组，核对 GPIO4_C5 由谁控制。GC05A2 驱动未开启，Debian 的 IQ 目录缺少匹配 OV13850 的文件 |

候选 Full 使用 ISP39。内核验收检查媒体控制器、V4L2 子设备、两类 PHY、CIF、
ISP V39 和 VPSS V10。软件依赖与实际接入分开验收。实装后按接口、模组和镜头
确定一套 IQ，再更新 BSP 和镜像验收，实测芯片 ID、媒体图、RAW、3A 及稳定性。

- 两种 DTB 单包各 32 项任务通过，SHA-256 均为
  `eb86baa92649e9329ffba35a54455e65eb7126acbc15cacc122b342e59ab2c2b`。
  反编译比较仅 I2C9 的 M0 与 M1 引用编号互换。BSP 拒绝九个误启用样本、
  M0 错接和 ISP 到 VPSS 错接。镜像检查函数也拒绝上述九个误启用样本。
- full-yr7635 和隔离候选 full 分别通过 241 和 481 项计划，均选中 DTB r13。
  离线模拟的 379 包列表选择 rk-camio-csi-isp39 0.1+r2 与 RKAIQ 6.33.0+rfr2，
  同 RT r11 配置和 DTB r13 一起通过核验，四个 ABI 和版本反例仍拒绝。
  该模拟只覆盖 CamIO 与内核依赖，不代表整盘安装或相机出帧。
- 默认主机测试 169 项通过，跳过 23 项可选样本。补入可信包后 191 项通过，
  唯一跳过的 ROS 相机依赖图用历史包元数据单独复测通过。RT 内核与 ISP39 的
  头文件、动态库、来源及不携带 IQ 的专项检查通过。
