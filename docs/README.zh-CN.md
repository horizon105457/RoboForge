# RoboForge 中文指南

[验证范围](status.md) · [设计决策](decisions.md) · [代理工作边界](../AGENTS.md)

[源码、组件和整盘的分发边界](distribution-boundary.md)

RoboForge 面向机器人实时 Linux 的系统集成与交付。当前预览版提供 Ubuntu 24.04 ARM64
根文件系统和 Orange Pi CM5 实时整盘镜像配方，采用 kas、Isar 和 BitBake 的原生配置与调度。

[CM5 整盘验收与换代条件](cm5-acceptance.md) · [板上实时策略配置](cm5-realtime.md)

[冻结源码 b269c2a](status.md) 已在两个独立空缓存目录生成 minimal 与 full 镜像，
两者均通过离线验证。full 的外层会话中断，原生制镜完成后使用
`./build.sh finish full` 单独导出。实板启动与外设功能仍待验证。

[阶段验收路线](roadmap.md)列出尚待验证的工作。

[取源说明](cloud-sources.md) · [单机身份与 SSH](identity.md) · [网络恢复](network-access.md) · [主机共享与热点上网](host-sharing.md) · [代理管理](proxy-manager.md) · [本地会话](desktop.md)

**选择 full**　Orange Pi CM5 核心板采用 RK3588S，默认载板为 CM5 Base，产品名沿用 `full`。
YR7635 MAIN V20 采用 RK3576，产品名为 [full-yr7635](../config/products/full-yr7635.yml)，需要本地独立 BSP。
两份 full 镜像已通过本地整盘构建和离线验收，共享 GNOME、ROS 2 和开发工具。YR7635 使用共享 CPU 和软件媒体路径。
两平台统一使用 [Mesa](desktop.md#gpu)。`show` 中的 `RF_GPU_DRIVER` 仅表示内核驱动选型，是否选择 GPU 功能看 `RF_FEATURES`。YR7635 本地 BSP 已启用 GPU 节点，渲染待验。
显示、网络硬件和加速能力见[验收范围](platform-architecture.md#full)。
`cm5-robot` 是 Orange Pi CM5 的测试配方，`robot.yml` 是软件叠加层。

**临时选择板型**　使用 `./build.sh show full --board RK3588s-opiCM5-base`、
`./build.sh plan full --board RK3588s-opiCM5-minicoreV2` 或
`./build.sh show minimal --board RK3576-yr7635`。板名也可写成全小写或原 MACHINE。
`--board` 只在本次调用覆盖继承后的 board，产物仍以配方名标识。切板须先移存已有 build/。
恢复任务时重复原参数。H1 调整了根分区 PARTUUID 的生成方式，首次升级会改变标识，之后仅改配方名不再改变标识。
RK3576 暂用 `full-yr7635`，统一 Full 的硬件前提见[分批方案](full-hardware.md)。

**板型迁移**　`minimal` 和 `full` 默认使用 CM5 Base。已有 MiniCore 站点配方若仅继承产品，需显式添加
`board: RK3588s-opiCM5-minicoreV2`。该板默认选择 I2C5 IMU，设置 `hardware: {imu: false}`
可切换到 UART1。首次选择 MiniCore 需[准备私有 BSP 层](cloud-sources.md#optional-bsp-layer)。用 `./build.sh show local-NAME` 核对 MACHINE、DTB_FILES 和 KERNEL_NAME。
更换底板也会改变系统分区 PARTUUID。两种底板的 Wic 不可混刷，详见[硬件适配](rockchip.md)。

各产品构建前均需审阅并接受 [DDR 和 BL31 固件协议](https://github.com/rockchip-linux/rkbin/blob/3e288fe814e059dd06833495f845cab04ac20a5c/LICENSE)。建议使用私有父目录，源码根目录须能由无特权构建用户遍历。

### U-Boot 自动启动

各产品继承板型默认值。若要切换 CM5 启动策略，在本地配方中设置下列字段。

```yaml
uboot:
  policy: unattended
```

| 策略 | 自动启动前的串口输入 | U-Boot 扫描顺序 |
| --- | --- | --- |
| `standard`（CM5 Base 默认） | 不倒计时，检查已有输入 | TF、eMMC、NVMe、SCSI、USB |
| `unattended`（MiniCore V2、cm5-robot 和无桌面控制示例） | 不倒计时，跳过按键检测 | TF、eMMC |
| `debug` | 等待一秒，可按键中断，列出启动候选 | 保留全局方法和原厂目标，含 PXE、DHCP、SPI |

CM5 只接受表中三种字符串。原先的 `uboot.bootdelay` 数值字段已移除。
[YR7635 本地验证配置](platform-architecture.md#y4)省略这个字段，固定从 eMMC 自动启动，跳过按键检测。无人值守模式下仍有串口日志，正常自动启动期间不能靠按键打断。
前两种策略跳过全局启动方法。三种策略均保留串口日志和单项 Extlinux 自动启动。
用 `./build.sh show local-NAME u-boot-rockchip` 查看策略和实际参数。
策略随新引导固件交付，更新 Linux 内核不会改写已部署的 U-Boot。
现场需分别验证启动介质、串口输入和 BOOT 键 Maskrom 恢复。

## 快速开始

Linux 主机需要 Bash、Python 3.10+ 和 PyYAML。身份工具还需 OpenSSH 客户端与 flock。
离线测试无需 Docker，依赖本地包的项目会按条件跳过。原生解析需要 Docker、flock、网络和非 root 工作区所有者。
首次运行会获取固定构建容器与 Isar。工作区路径不能包含冒号。

共享开发镜像使用公开口令 `robot` / `robot` 和免密 sudo，请隔离网络。
完成上方固件协议审阅后，可直接构建 minimal。构建会自动补齐受管输入，两个默认产品都按匿名方式获取受管模块，无需登录 GitHub CLI。

```sh
git clone https://github.com/horizon105457/RoboForge.git
cd RoboForge
./build.sh build minimal
```

构建 full 前，先核对[源码访问要求](cloud-sources.md#full-build-prerequisites)并审阅接受 [Arm 固件条款](../layers/meta-roboforge-rockchip/NOTICE.md)和 [RKNN SDK 许可](https://github.com/airockchip/rknn-toolkit2/blob/v2.5.0/LICENSE)。
full 的 CSI 路径还使用 RKAIQ。构建前请确认有权使用[受限头文件和运行库](distribution-boundary.md#rkaiq-6330)。上游包可以下载，不能据此推定可以分发 CSI 插件或镜像。

若要构建两个产品，从同一提交在本机复制第二份源码，隔离构建目录。该操作不会带入未提交改动。

```sh
git clone --no-hardlinks . ../RoboForge-full
cd ../RoboForge-full
./build.sh build full
```

仅构建 full 时，在全新克隆中执行最后一条命令即可。交付件分别位于各自的 `output/`。
如只需预演，可在对应目录执行以下检查，按需将 minimal 替换为 full。

```sh
./build.sh test
./build.sh prepare minimal
./build.sh show minimal
./build.sh plan minimal
```

## 受管模块取源

[模块注册表](../config/modules.yml)声明渠道，配方选择版本。首次运行 `./build.sh prepare full` 补齐受管资源。
`./build.sh prepare full --refresh --check` 预览上游版本，`./build.sh prepare full --refresh dronecan-tool` 主动刷新单个模块。
构建优先使用本地发行包或源码，缺少合规输入时自动补齐。仅允许使用本地受管输入时，运行
`./build.sh build full --offline`。该选项不限制 Kas、APT 或其他第三方来源。
`show`、`plan`、`parse` 不补齐受管输入。刷新共享缓存会影响跟踪相同渠道的其他产品。
具体采用的版本见交付目录的 `delivery.json`，安装结果见镜像清单。详见[模块契约](module-contract.md)。

## 产品配方与本地覆盖

- [minimal](../config/products/minimal.yml) 是可独立构建的 CM5 整盘，含 RT 内核、板级硬件、网络、mDNS、恢复热点、代理管理、SSH 和 sudo。
- [full](../config/products/full.yml) 增加精简 GNOME、GPU、实时隔离、开发环境、[本地遥测](modules.md#telemetry-release)、Docker、CamIO、多媒体和无模型推理。作为通用交付目标，公开前需完成源仓及二进制分发审核。

两个产品都使用[全局默认值](../config/default.yml)。桌面、GPU 固件与现场身份独立选择。
用 `./build.sh init-local full lab-03` 为单机创建私有差分，先执行 `./build.sh prepare local-lab-03`，之后选择 `local-lab-03`。
无桌面机器人可用 minimal 叠加 [robot-runtime](ros2-modules.md)，保留 ROS 2 控制、实时隔离和 CAN 工具。

通用开发镜像的主机名、用户名和密码均为 `robot`，仅用于隔离调试。组装根文件系统时生成登录密钥，主机密钥与 machine-id 在设备首启时生成。首次连接须对照设备控制台指纹。
`--board` 可指定板型。本地配方可固定两对密钥。Wic 旁的 `LOGIN.txt` 说明如何使用随附的 SSH 配置。详见[单机配置](identity.md)。

本地覆盖是可选的普通配方。例如在同一实验室需要区分多台设备时，可以使用
`config/recipes/local-lab.yml`。该文件由 Git 忽略，和产品配方使用同一个 `extends`
机制。映射逐项覆盖，列表整体替换。开发者也可以直接在自有产品配方里设定主机名。

```yaml
extends: [../products/full.yml]
system:
  hostname: lab-robot-03
ssh:
  authorized_keys: [local/operator.pub]
```

`system.hostname` 仅填写主机名，不含 `.local`。默认值为 `robot`，与板型、芯片和登录名独立。
Avahi 直接使用系统主机名，示例对应 `lab-robot-03.local`。同一网络的多台设备建议使用不同名称。
`system.network.mdns: false` 可单独关闭发布和解析组件，关闭网络总开关也会停用它们。
主机名解析要求客户端支持 mDNS 且网络允许组播。任务图预演不能证明真实网络可达。

- 首次运行 `./build.sh prepare local-lab` 补齐资源。使用 `./build.sh show local-lab` 查看最终主机名、启用能力、组和包，使用
  `./build.sh plan local-lab` 预演任务图。已有镜像可以在原有 verify 命令上加
  `--mdns lab-robot-03` 核对静态配置。
- 开发用户 `robot` 默认有免密 sudo。full 另有 Docker 权限。CLI、GUI 自动登录需显式选择。
  串口自动登录默认关闭。SSH 默认支持密码和公钥，设置 `ssh.password_authentication` 为 false 可仅允许公钥，禁止 root 登录。
- `user.sudo` 可选 `disabled`、`password`、`passwordless`。
  `init-local` 新建单机配方采用密码 sudo，默认不加入 Docker 组。自动生成私有初始密码，或用 `--password` 自行输入。可直接在本地配方中修改 `user.password` 字符串。
  兼容旧 `user.password_file` 哈希输入，单层配方只选一种。手写差分未覆盖时仍继承公开密码。
  仅在隔离的可信工作区中注入身份材料，保护构建目录和带身份的交付物，不提交凭据。
- `user.device_access` 控制硬件提供方声明的组，`user.groups` 追加已有组。
  `features.docker.user_access` 单独控制 Docker 组。关闭 sudo 时也要审查 Docker 组，
  它具有[管理员级权限](https://docs.docker.com/engine/install/linux-postinstall/)。
- full 中的 ROS 2 和 OpenCV 提供 C/C++ 和 Python。Jazzy 安装 Fast DDS、Cyclone DDS 和 Zenoh，
  默认使用 Cyclone DDS 与本机发现。可在 `features.ros2.dds` 指定实现列表和默认值。
  登录 shell 加载 ROS 环境，服务自行加载软件包环境。发现策略同时交给系统与用户服务管理器。
  Foxglove 与相机实例的[直连配置](camera.md#地面站与按需启动)由本地配方选择。禁用 ROS 2 不会选入通用 ROS 层，
  显式选择 ROS 相机层的配方仍可自行引入该软件源。Docker、Compose、自启动和用户授权分别配置。
- 首选 `system.network.nm_network_access.config_file` 引用私有 YAML，由[配网模块](network-access.md)在安装和每次启动时同步。
  共享产品默认启用该模块，主动连接 `RoboForge-Setup`，示例密码 `RoboForge123`，优先级 -100。
  指定私有 `config_file` 会整体替换示例，设为 `null` 跳过示例。维护 AP 默认密码为 `12345678`，
  可用站点文件的 `ap.auth.psk` 覆盖。
- `system.network.networkmanager.profiles` 可选用原生 NetworkManager 文件，例如 `[local/lan.nmconnection]`。
  不同文件的文件名需唯一。构建按 root 所有、0600 权限安装至 `/etc/NetworkManager/system-connections/`。
  在连接文件中配置地址、自动连接优先级或无线接入，修改后可由 NetworkManager 重新载入。
  含凭据的文件与对应交付件仅供私有工作区使用。本次只测配方传递，未注入真实配置。
- `user.linger: true` 让登录用户的服务管理器随开机启动。普通服务默认留在通用 CPU 域。

## 使用已发布的 deb

共享产品均通过[通用发行配方](../layers/meta-roboforge-modules/classes-recipe/roboforge-binary.bbclass)
引用已发布的 deb，校验 SHA-256 后由 Isar 放入本地 APT 仓库。站点覆盖仍由镜像配方单独安装。
[代理管理](proxy-manager.md)也采用这一流程。开发副本 `src/nm-network-access/` 和 `src/proxy-manager/`
供编辑和单元测试使用，不参与产品取源。详见[配网更新与验收](network-access.md#版本与验收)。

仅在取源批次包含 `private: true` 的模块时使用宿主 GitHub CLI 登录。公开模块可匿名取源。
共享产品按版本和 SHA-256 固定四个普通应用的同名 deb。更新时同时修改版本和摘要。

## 源码模块接入

[相机模块](camera.md)说明 `camio` 和 `scam-ros2` 两仓的选装方式、数据路径和包级核验。

产品用 `enabled: true` 启用模块。源码渠道须明确分支，按项目选择 debian、ros2 或 recipe。通过 source.commit 固定提交，显式 null 恢复跟踪。映射递归合并，安装列表整体替换。平台配方和本地模型归入 native，发行版包归入 packages。
普通 Debian 工程通过 `source.depends` 声明本次构建需要的 BitBake 提供方，用 `source.provides` 声明额外包名。组件自身仍维护 Debian 依赖。设置 `deb: {enabled: false}` 强制源码构建。
只有额外上游补丁、平台子工程等特殊情况才需专用配方，继承 roboforge-module，按需用 RF_MODULE 声明归属。

使用 `./build.sh show 产品名 配方名` 核对 `RF_MODULE_FILE`、工作目录、
架构、构建选项和实际解析出的提交。
模块仓通过 Debian 元数据声明架构和依赖，特有环境要求放在模块配置阶段或 CI。
详见[模块接入说明](modules.md)。

## 软件包选择

默认跳过推荐依赖。Ubuntu 产品通过 [APT 版本偏好](../layers/meta-roboforge-products/conf/distro/ubuntu-transitions.pref)
降低常见 Snap 过渡版本的优先级，所有应用共用一条规则。有原生 deb 时通常优先选用，
只有过渡包时仍可安装。该规则依赖版本命名约定，无法识别所有 Snap 安装途径。

## 构建与交付边界

在专用 Linux 构建机上运行 `./build.sh build minimal`。工作区会以可写方式映射到容器。
`build` 使用 Isar 的 rootless 环境，并在容器内启用 SYS_ADMIN、解除
seccomp、AppArmor 和 systempaths 限制。只使用可信的配方与源码，个人私钥留在工作区外。构建目录和整盘交付含调试凭据，限制访问。

匿名访问受 GitHub 请求限额约束。受管模块遇到临时网络错误时最多重试两次。
默认内核和设备树共用浅克隆缓存。若分支已前移，取源程序会加深历史以查找锁定提交，
不会改用新的分支头。超过 1024 层仍无法验证时，请检查锁定版本及[镜像配置](rockchip.md)。
引导环境构建日志会保留每种 APT delayed-item 警告的首条记录并汇总重复次数。

离线检查需要在 `PATH` 中找到 `sgdisk`、`debugfs`、`e2fsck` 和 `dumpe2fs`，通常位于 `/usr/sbin`。
交付后在工程根目录运行 `./build.sh verify "$delivery/image.wic"`，按清单识别共享产品和桌面。核验需 sgdisk、debugfs、e2fsck、dumpe2fs、dpkg-deb、fdtget 与 lsinitramfs。
可用 `./build.sh prepare minimal` 或 `./build.sh prepare full` 提前补齐受管输入。
获取 full 输入前请先核对[快速开始](#快速开始)中的访问权限和许可。
full 保留 YOLO 与 LLM，默认不带模型。CamIO、YOLO、LLM 均按固定提交构建。
[取源与交付表](cloud-sources.md#acquisition-and-release)列出各组件的来源、校验和分发范围。

[工作区、交付与端侧目录](directories.md)统一规定文件归属。
prepare 不操作构建目录。同产品构建复用工作区，切换产品请使用独立副本或先移走原构建目录。
旧版无标记工作区先另行保存。查询不会清空上次构建。整盘成功后经 GNU cp 自动导出至
`output/<配方名>-YYYYMMDD-HHMMSS/`（UTC）。单包构建保留在 `build/tmp/deploy/`，请在下一次构建前完成核验。
当前 Ubuntu 软件源随时间变化，完整复建还需要固定软件源快照。

## 工程边界

| 位置 | 职责 |
| --- | --- |
| `config/recipes/`、`config/boards/` | 本机差分与板级路由，叠加到原生 kas 配方 |
| `config/products/` | 选择顶层包和产品来源 |
| `kas/` | 固定框架版本、声明 layer 和构建参数 |
| `layers/meta-roboforge-core/` | 通用装配及软件包选择 |
| `layers/meta-roboforge-products/` | 目标文件系统与交付形式 |
| `layers/meta-roboforge-rockchip/` | 板型选择、芯片、内核与引导集成 |
| `layers/meta-roboforge-modules/` | 可选 Git 源码构建适配，模块实现归开发仓 |
| `layers/meta-minicore/` | 选用 MiniCore 时由 kas 按固定提交检出的私有 BSP 层，首次使用需[准备源码](cloud-sources.md#optional-bsp-layer) |
| `src/bsp-orangepi-cm5/` | 可选开发仓，工作树改动不参与默认构建 |
| `tests/` | 离线策略测试与原生配置验收 |

共享产品默认使用 C.UTF-8 和 UTC。minimal 无桌面，full 使用[精简 GNOME 与 GPU](desktop.md)。
[运行时维护](rockchip.md#kernel-and-dtb-maintenance)使用板级内核元包和 u-boot-menu，按完整版本安装内核和设备树，默认直接引导最高版本。
早期 FAT 设备需要单独迁移，不能照搬新布局的升级流程。
板级验收和自有签名 APT 源尚待完成。无桌面控制产品可独立选择 RT 策略，
相机、容器、图形界面和计算加速均按产品需要引入。

[本地推理](inference.md) · [模块接入](modules.md) · [贡献指南](../CONTRIBUTING.md) · [GPL-3.0-or-later](../LICENSE)
