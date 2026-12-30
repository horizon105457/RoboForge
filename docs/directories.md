# 构建工作区、镜像交付与端侧目录

## 构建机

| 位置 | 职责 | 生命周期 |
| --- | --- | --- |
| `config/`、`layers/`、`local/` | 配方、构建层、单机身份及站点输入 | 独立维护。专机材料不进 Git |
| `private/` | 仅构建机本地保存的资料 | 与 output 一样在构建器中屏蔽，不作输入 |
| `src/` | 可选的模块开发工作区 | 主仓库忽略，可完全不存在。仅供开发和显式指定的源码测试 |
| `build/` | 当前一次原生任务的配置、日志、临时文件与 Isar deploy | 同产品复用，切换产品前保存证据 |
| `cache/` | Isar、下载与 APT 包缓存、sstate、ccache、容器账号映射 | 跨任务复用，可重新获取的输入仍受上游可用性约束 |
| `output/` | 独立的整盘交付 | 用户保管。移动或移走交付件不影响重新构建 |

`./build.sh` 使用工作区独占锁。`prepare` 与 `prepare --refresh` 共用下载缓存，保留现有构建作业。同产品重试保留临时文件，切换产品请使用独立副本或先移走原构建目录。

请勿把源码、唯一产物或其他需要保留的文件放在新工作区。跨任务测试用的 deb 和相关源码应另存到私有测试目录。

Isar 无特权构建会将镜像用户映射到宿主的从属 UID 和 GID。旧 rootfs 的用户家目录和
APT 的两个 `partial` 目录可能因此无法由宿主用户遍历，导致回收预检失败。
先核对宿主侧属主和权限，保留目录原状。需要保留旧工作区时，经确认可在同一文件系统上
将整个工作区移至 `private/`，不递归改权限。此操作不释放磁盘空间。

若磁盘保护等原因在 `do_image_wic` 成功后中止任务，先保留工作区、核实剩余空间。
同一任务可用 `./build.sh finish PRODUCT` 完成收尾。它要求产品匹配、配置未变、已有单份 Wic
及 bmap 且尚未成功导出。已有原生元数据时只重试宿主导出。原生预演只允许剩余的 image、deploy 和 build 任务。
该入口不清空工作区，不降低磁盘保护，也不从 `output/` 读取镜像。

`show`、`plan`、`parse` 在容器内临时使用同名工作区。kas 要求组合配置位于同一仓库，
因此每次查询重写 `cache/query.yml`。实际构建独立生成 `build/product.yml`。查询只读取受管模块缓存，Kas 仍可能获取框架仓库，查询也可能缓存元数据，
不会复用或覆盖上次任务的 deploy。容器中的 `/work/output` 是只读空目录。构建配方不能从交付件反取输入。

## 独立交付

整盘构建成功后，主机从本次 deploy 选取 Wic、配套引导文件、两套包清单和 SBOM。
导出脚本用 GNU cp 保留稀疏布局，文件系统支持时使用 reflink。临时目录与成品位于同一文件系统，
完成校验和清单后以重命名发布。导出失败时命令失败，隐藏的 `.partial-*` 目录只用于排障。
单包、预取、查询和普通 rootfs tar 任务不生成整盘交付。

```text
output/<recipe>-YYYYMMDD-HHMMSS/
    image.wic
    image.wic.bmap
    delivery.json
    SHA256SUMS
    boot/
        image-vmlinuz
        image-initrd.img
        <board>.dtb
        u-boot-<machine>_<version>_arm64.deb
    manifest/
        image.{manifest,cdx.json,spdx.json}
        image.wic.{manifest,cdx.json,spdx.json}
    LOGIN.txt           # 以下文件随启用 SSH 的整盘交付
    ssh_config
    known_hosts         # 仅固定主机身份
    login.pub
    host.pub            # 仅固定主机身份
    fingerprints.txt
    private/id_ed25519  # 仅登记外部登录公钥时省略
```

目录名使用实际配方名（含 `local-`）和 UTC 完成时间。同名冲突拒绝覆盖。按配方筛选后按时间戳排序即可。
登录材料按根文件系统任务隔离在 `build/tmp/work/.../rf-identity/access`。原生部署记录绑定 bmap、登录公钥和授权列表摘要，固定模式再绑定主机公钥。导出重试复用该目录，重新执行根文件系统安装时重新准备材料。缺失或错配时停止，保留现场核对原作业，不能混用其他构建的密钥。

`delivery.json` 的 `provenance` 记录集成提交、Git 可见的工作区改动标记、构建器、Isar、内核和 U-Boot 提交。无 Git 的源码归档将提交和改动标记记为空。`config_sha256` 只覆盖选定功能、内核、启动策略、认证模式与包选择等公开配置，不含密码、网络配置及站点路径。它不能证明可复现性。旧交付缺少来源时应保留未知状态。`finish` 沿用原作业记录。

不维护 latest、deployed 或构建索引。烧录、设备接入和部署状态由外部流程负责。
`delivery.json` 记录配方、板型、内核、DTB、启动策略、账号、模型目录选择、时间和 Wic 摘要。
`SHA256SUMS` 覆盖清单本身以外的全部交付文件。哈希只能核对内容一致性，操作前应确认来源。

```sh
# 替换为明确选定的一次交付
d=output/minimal-YYYYMMDD-HHMMSS
(cd "$d" && sha256sum -c SHA256SUMS)
./build.sh verify "$d/image.wic" --mdns robot
```

核验器自动选择同目录的引导包。原生 deploy 布局仍可显式传入 `--uboot-deb`。
新版交付自动核对登录公钥和主机身份。仅固定主机身份的镜像内包含主机私钥，交付目录可能包含登录私钥。
整份交付与构建现场均按私有资料管理。详见[身份说明](identity.md)。

## 端侧

主用户由配方 `user.name` 指定。账号创建后，镜像在该用户的 Home 中建立下列目录，归本人及其主组所有，
权限为 0700。无主用户时跳过。目录在构建时准备，无首启脚本或常驻目录管理服务。

| 目录 | 内容 | 预建范围 |
| --- | --- | --- |
| `~/apps/` | 可独立运行的用户应用安装树，保留上游安装布局 | 两个共享产品及其派生配方 |
| `~/dev/` | 可编辑源码、构建树及实验工作区 | 两个共享产品及其派生配方 |
| `~/data/` | 用户管理的录制、数据集和标定成果 | 两个共享产品及其派生配方 |
| `~/models/` | 用户管理的模型，不自动下载权重 | 启用 NPU 的配方，默认 full 及其派生配方 |
| `~/.config/` | 用户配置，服务单元按需放到 `systemd/user/` | 两个共享产品及其派生配方 |
| `~/.local/bin/` | 用户命令 | 两个共享产品及其派生配方 |

稳定运行的应用不依赖 `~/dev` 中间产物。应用按需创建子目录，遵循 XDG 配置，
默认使用 `~/.local/share`、`~/.local/state` 和 `~/.cache`。保留 `~/.ssh`、`~/.ros` 等原生位置。
用户服务由 `systemctl --user` 管理，需无人登录运行时显式启用 `user.linger`。

全局配置归 `/etc/<module>/` 或对应系统的原生目录。Debian 包维护只读程序、库和默认资源，
分别使用 `/usr/bin`、`/usr/lib`、`/usr/share`，保留 ROS 的 `/opt/ros` 等上游布局。
包提供的用户服务单元可放在 `/usr/lib/systemd/user`。支持分层配置的用户程序可依次加载包默认值、
全局配置和用户覆盖。系统服务按需使用 `/var/lib`、`/var/cache`、`/run` 下的专属目录。
特权服务只加载受系统管理的程序与配置。用户可编辑的文件由对应用户的进程消费。

### 单机资产登记

设备配方可以同时引用[模型包](inference.md#构建时选择)和标定数据。示例中的文件由设备维护者准备。

```yaml
extends: [../products/full.yml]
user:
  calibration_files:
    - local/unit/calibration/rig.yaml
    - local/unit/calibration/stereo.yaml
native:
  rkrobot-yolo-model:
    inputs: {bundle: local/models/detector}
  rkrobot-llm-model:
    inputs: {bundle: local/models/text}
```

只登记需要交付的 YAML 文件，文件名限字母、数字、下划线和短横线，扩展名为 `.yaml`，不得重名。
构建按原文件名放入主用户的 `~/data/calibration/`，目录权限 0700，文件权限 0600。
这批文件与其他单机输入一起计入任务签名，个性化根文件系统不写入共享状态缓存。
交付目录的 `delivery.json` 记录标定文件名和 SHA-256。`./build.sh verify` 从归档的
`image.wic` 复核内容、属主和权限。设备上修改文件后，后续重建仍以显式登记的主机输入为准。

模型由 Debian 包安装到 `/usr/share/roboforge/models/{yolo,llm}`，与两套运行时的默认路径一致。
共享产品不登记现场资产。资产交付沿用数据中的标定和验证状态，应用按实际设备及采集模式绑定。
安装这些文件不会启用采集、推理或控制服务。
