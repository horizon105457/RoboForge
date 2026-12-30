# RC.2 工程治理方案 V2

基线为 main 的 414db28，上一候选为 v0.1.0-rc.1（b269c2a）。本文定义本轮八个批次的范围、验收条件和证据。RC.2 是目标，发布状态见[当前记录](status.md)。源代码、配方、服务和交付契约由集成仓库维护，组件实现和组件测试归各自上游仓库。

保留 kas、Isar、BitBake、Debian、systemd、rootless 构建器及根目录启动器。保留 YAML 继承、板级和功能分层、minimal 与 full 两个产品、Wic、Manifest 和 SBOM。优先复用已有字段、原生任务和测试工具。此次不扩大到 OTA、A/B、机群管理、新板型或实时性能承诺。

## 1 · P0-01 登录与主机身份

修改产品解析器、init-local、镜像 session、SSH 准备和配置脚本、交付器及身份测试。登录者持有登录密钥，设备持有主机密钥。用已有字段选择生命周期，不增加场景开关。

| 对象 | 输入 | 生命周期 |
|---|---|---|
| 登录 | login_key，可附加公钥 | provisioned，固定密钥跨构建复用 |
| 登录 | 仅 authorized_keys | external，私钥留在工作站 |
| 登录 | 未提供密钥 | build，每次独立生成根文件系统时生成 |
| 主机 | host_key | provisioned，固定指纹，可预登记 |
| 主机 | 未提供密钥 | firstboot，原生首启生成，重启沿用 |
| SSH 关闭 | 不指定 SSH 密钥 | disabled，无登录材料 |
| machine-id | 系统默认 | systemd 首启建立，无遗留 D-Bus 身份 |

- A01–A05 验证共享及单机密码登录默认开启、显式关闭、公钥来源与独立性。关闭密码认证不影响控制台。继续禁止 root 直接登录。公共开发凭据给出非交互提示，覆盖继承配方。
- A06–A07、A13–A15 固定身份跨构建一致。首启模式不装主机密钥，不伪造指纹，客户端按实际设备记录信任。单机初始化固定两种密钥，恢复口令独立随机。仅导出管理者所需文件，保留既有私有配方。新单机使用密码 sudo，默认不加入 Docker 组。共享产品保留开发权限。
- A08–A12 板端用同一未启动镜像检查两台设备的主机指纹和 machine-id 各自不同。分别确认指纹，连续重启三次保持稳定。重刷固定设备保持主机指纹，验证密码、公钥及断网恢复。

## 2 · P1-01 重试和交付

修改镜像任务、身份准备和导出检查。查询、预取及普通单包操作不生成设备身份。复用根文件系统时保留其登录授权，重新生成时隔离新旧任务材料。

- C01–C08 测试已有目录、生成中断、重新生成、固定身份、首启导出、宿主导出失败恢复和错配拒绝。finish 不重建磁盘或身份。
- C09–C10 验证活动作业互斥，保留 full 冷构建完整日志、原生任务与外层退出码。要求同一次启动器返回 0 并自动导出。RC.1 的 143 和恢复导出单独记录。仅在复现后调整信号处理。

## 3 · P0-02 轻量机器人环境和发行

以 minimal 叠加 robot-runtime，共享片段只选 Jazzy、控制器、DDS、实时隔离和 CAN 工具。维护配置、原生夹具、模块指南和[发行边界](distribution-boundary.md)。

- B01–B03 解析、原生计划和最终清单分别检查必要功能及 GNOME、Docker、RKAIQ、RKNN、RKLLM 等排除项。
- B04–B08 验证匿名干净构建、ROS 加载、full 能力不退化、公开 CI 无受限下载。启动固件仍需单独审核。未来公共下载须移除维护者登录授权、身份秘密和站点材料，采用首启主机身份。自建交付始终私有。

## 4 · P1-03 相机配置

修改模块输入、镜像安装与离线检查。普通 inputs.config 只交付配置。原 config_file 保留 VIO 绑定、标定和网络事件，禁止二者同时出现。传感器格式和数据管线归 CamIO。

- E01–E08 验证无标定 UVC、自定义实例与分辨率、无自动监听、原 VIO 正反例、冲突拒绝和输入变化触发重建。
- E09–E10 板端验证 UVC 采集重启及 VIO 网络恢复、预览。

## 5 · P1-05 来源追踪

扩展原生部署记录及 delivery.json。G01–G10 覆盖集成提交、工作树状态、Builder 摘要、Isar、内核和 U-Boot 选择、非敏感配置摘要、身份模式、恢复原作业来源、旧格式识别及 SHA256SUMS。模块和包版本沿用原清单。排除凭据、网络内容、私有路径及其可猜测摘要。动态软件源仍会改变构建结果。

## 6 · P1-02 产品验收

扩展 verify_sdmmc.py 的静态断言。D01–D06 验证共享产品必要包、禁止包、默认服务和模型。D07–D11 拒绝首启密钥残留、固定身份缺失、错误内核和声明冲突。允许本地合法裁剪与标准内核。D12 默认检查不执行目标程序。QEMU 扩展检查限可信输入并显式选择。

## 7 · P1-04 和 P1-06 持续验证与文档

- F01–F09 普通 PR 跑 L0 主机测试。可信提交受控执行 L1 原生解析和计划。L2 按变更运行可信包测试，必要夹具缺失不得报通过。公开任务不接触敏感输入。L3 整盘、L4 实板独立批准。
- H01–H08 检查中英文入口、完整配方示例、共享与固定身份、外部公钥和纯公钥四种流程、工具依赖、链接、工作区和离线范围。删除不受支持的原生 kas 示例。干净环境复核上手流程，记录观测资源消耗。

## 8 · RC 回归与放行

每批使用 ./build.sh test，检查差异及失败路径。涉及产品或层时串行执行 show 和 plan。区分主机、原生元数据、可信包、磁盘、实板和时序证据。跳过项须说明原因。旧镜像和交付不能作为输入。

另行批准后分别冷构建 minimal、full、轻量和固定身份派生镜像，核对磁盘、清单、SBOM、身份、来源、默认服务与站点隔离。执行[板端检查](cm5-acceptance.md)和本页专项验收。本轮暂停整盘和实板，未完成项保持开放。

## 维护与复核入口

| 批次 | 实现入口 | 快速回归 |
|---|---|---|
| 1 | [配方解析](../scripts/product.py)、[单机初始化](../scripts/init_local.py)、[镜像会话](../layers/meta-roboforge-products/recipes-core/images/session.inc) | test_init_local、test_sessions、test_profiles |
| 2 | [启动器](../build.sh)、[密钥准备](../layers/meta-roboforge-products/recipes-core/images/files/prepare-ssh)、[交付器](../scripts/delivery.py) | test_product_inputs、test_init_local、test_profiles |
| 3 | [功能片段](../config/overlays/robot-runtime.yml)、[夹具](../tests/fixtures/recipes/robot-runtime.yml) | test_overlays 和 community 原生计划 |
| 4 | [相机安装](../layers/meta-roboforge-products/recipes-core/images/files/configure-station)、[相机指南](camera.md) | test_station |
| 5 | [来源记录](directories.md)、[平台版本](../layers/meta-roboforge-rockchip/conf/machine/include/rk3588-family.inc) | test_product_inputs、test_init_local，核对两个提供方的 SRCREV |
| 6 | [离线核验](../tests/verify_sdmmc.py) | test_profiles、test_station，获批后核验新交付 |
| 7 | [原生回归](../tests/native.sh)、[社区工作流](../.github/workflows/native.yml)、[验证分级](../CONTRIBUTING.md) | test_documentation，按变更选择可信包测试 |
| 8 | [状态](status.md)、[发布检查](roadmap.md) | 全量主机和原生回归，未通过的发布条件保留开放 |

使用 `./build.sh test --require 测试模块名` 单独复核表中测试。所选用例为空或跳过即失败。全量主机检查仍允许缺少可选夹具。执行原生回归前，在可信环境分别为 minimal 和 full 运行 `./build.sh prepare 产品名`，再对 telemetry、telemetry-dev、robot-runtime 逐一运行 `./build.sh fixture prepare 夹具名`。运行 `bash tests/native.sh`，具备 MiniCore 层时还会检查该载板。公开验证只运行 [community 子集](../CONTRIBUTING.md#validation-levels)。

## 批次证据

本节按批次记录可复核的结果。静态检查和计划不得替代实际运行。

- Batch 1 复核 Isar d8a42c3 的 sshd-regen-keys 0.5 和 image-postproc-extension，保留原生生成和 machine-id 初始化。新测试先出现 8 个预期差异，修改后 128 通过、19 跳过。两个共享产品 show 均为 build 登录、firstboot 主机、密码开启。plan 分别为 205 和 494 个任务。板端 A08–A12 待验。
- Batch 2 主机 129 通过、19 跳过。核对 do_rootfs_install 原生任务目录生命周期，以私有任务材料配合公钥和 bmap 摘要。合成交付拒绝错配，恢复后重新导出成功。实际增量构建、活动容器中断与 C10 待验。
- Batch 3 主机 130 通过、19 跳过。复核共享片段仅含 features 与 packages。robot-runtime 夹具 prepare、show 和 plan 通过，rt、realtime、ros2 与 Cyclone DDS 生效，218 个计划任务。实际包清单和匿名冷构建待验。
- Batch 4 主机 132 通过、19 跳过。复核普通配置与 VIO 共用安装权限，变化纳入 RF_SITE_FILES。用两种宽度验证安装内容变化且没有服务操作。minimal 与 full 的 show、plan 通过（205、494）。实际重建、UVC 和 VIO 待验。
- Batch 5 主机 133 通过、19 跳过。核对共享产品 show、plan（205、494）及 Linux、U-Boot 的实际 SRCREV，仍为 008bd5ef 与 62664149。验证保存原作业来源、排除网络和密码文件、旧记录及导出摘要。未实测整盘来源。
- Batch 6 主机 135 通过、19 跳过。检查 verify --help 与静态分支，合成反例覆盖缺包、禁装项、错误 SSH 声明、遗留 machine-id 和标准内核。未执行目标程序。实际盘内包名和服务仍待验。
- Batch 7 主机 136 通过、19 跳过。文档完整示例和本地文件链接检查通过。community 本地串行检查通过（218、205）。缺少网络包时严格模式返回非零，复核后补充明确的失败提示。远端工作流和全新宿主上手测试待验。
- Batch 8 全量主机初次 138 通过、19 跳过。工作区锁竞争、首启服务缺失和固定身份残留的反例通过。审查后补充普通相机配置误启动 VIO 的离线检查与反例。最终 158 项中 139 通过、19 跳过、0 失败。严格模式的文档正例通过，缺少网络包的反例明确失败。
- 完整原生回归 `bash tests/native.sh` 在当前可信工作区退出 0。依次通过 base、telemetry、telemetry-dev、MiniCore 的 5 组计划、cm5-robot、cm5-vision、robot-runtime、minimal 和 full，共 13 组。最后三组分别为 218、205、494 个计划任务。未执行构建任务。
- 跳过项缺少可信夹具。相机 4 项，推理与 NPU 3 项，网络 5 项，minimal 原生交付 3 项，DroneCAN、代理、发布包、遥测各 1 项。没有使用历史镜像或交付补齐。

### 尚未放行

本轮证据止于本机主机测试和原生元数据。未执行远端 CI、全新匿名环境复现、可信包构建与安装、整盘构建、刷写或实板测试。下一轮先按 [L2](../CONTRIBUTING.md#validation-levels) 补齐变更涉及的可信包，再按单独批准的范围完成 L3、L4。特别记录 full 启动器退出码与自动导出、两台设备首启和重启指纹、固定设备重刷、普通 UVC 与 VIO、资源峰值。软件分发审查仍独立进行。
