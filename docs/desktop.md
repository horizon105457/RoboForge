# 本地控制台、桌面与 GPU

minimal 默认无桌面。三板的 full 默认启用 GNOME、Xorg 和 GPU。YR7635 的过渡配方 full-yr7635 安装 GNOME，未显式选择 GPU 软件，MAIN V20 自 DTB r12 起接入 HDMI，实板输出待验。私有差分可选 `features.desktop.mode` 为 `none`、`cli`、`xfce4` 或 `gnome`。
CM5 的 cli 使用 HDMI tty1，XFCE 使用 LightDM，GNOME 使用 GDM，图形会话使用 Xorg。共享配方默认关闭自动登录，带有公开的开发密码。请在[单机配方](identity.md)覆盖。

full 只显式选择 GDM、GNOME Shell、会话服务、设置、终端、文件管理器、文本编辑器和密钥环等必要组件。
不安装完整 ubuntu-desktop 元包，关闭推荐包、桌面动画和打印通知，默认不选浏览器及额外音频服务。
保留 GNOME 控制中心用于开发调试。未实测桌面空闲内存、启动时间及图形加速效果。
中文语言包和 CJK 字体由本地 locale 触发。

## GPU

[共用配方](../layers/meta-roboforge-rockchip/conf/features/gpu.inc)只提供 Mesa。产品使用 `features.gpu.enabled` 选用 GPU。SoC 通过 `RF_GPU_DRIVER` 选择 Linux DRM 驱动。桌面、显示输出和离屏渲染分别验收。

| 板型 | GPU 与调度接口 | 内核模块 | Noble Mesa 入口 | CSF 固件包 |
| --- | --- | --- | --- | --- |
| RK3588s-opiCM5-base、RK3588s-opiCM5-minicoreV2 | Mali-G610，CSF | panthor.ko | panthor_dri.so | rockchip-gpu-firmware |
| RK3576-yr7635 | Mali-G52，Job Manager | panfrost.ko | panfrost_dri.so | 禁止带入 |

### 构建与离线检查

```sh
./build.sh show full --board RK3588s-opiCM5-base
./build.sh show full --board RK3588s-opiCM5-minicoreV2
./build.sh show full --board RK3576-yr7635
./build.sh show full-yr7635
```

1. 将上面的 `show` 换为 `plan` 核对依赖。前三项应在 `RF_FEATURES` 中包含独立的 `gpu`，选择 `libgl1-mesa-dri`、`libegl-mesa0`、`libgbm1`，默认开发账户具有 render 组权限。第四项和 minimal 应关闭 GPU 功能。驱动选型仍会显示，桌面或其他设备也可引入 Mesa 和 render 组。
2. 对匹配的内核包检查对应 DRM 模块、模块索引和配置。另一种 DRM GPU 驱动、MALI400、MALI_MIDGARD 和 MALI_BIFROST 均不得启用。板级 DTB 单独核验。CM5 启用 GPU 时检查节点为 okay。YR7635 选用 Panfrost 时核对 GPU 节点启用、mali-supply 指向 vdd_gpu_s0，以及 job、mmu、gpu 中断名称。首版不启用 GPU 动态调频，需实测供电与时钟。
3. 对可信交付执行 `./build.sh verify --board "$BOARD" "$WIC"`。新交付的 `gpu_driver` 记录启用的驱动，功能关闭时为 `null`。旧交付兼容 `gpu_stack`，两个字段冲突时拒绝。更早的 CM5 交付按固件包识别。启用时核对上表、内核模块索引、三个 Mesa 包与 DRI 入口。仅 Panthor 校验固件及许可摘要。离线结果不能证明驱动已绑定。

### 实板验收（另行授权）

按板记录镜像摘要、内核、DTB、Mesa 版本、测试用户、负载与日志。两块 CM5 分别验收。各项记录通过、失败或未测。应用缺失或设备未启用时记未测。

| 项目 | 通过条件 |
| --- | --- |
| DRM 与权限 | 从 `/sys/class/drm/renderD*/device/driver` 找到对应驱动，普通产品用户能打开匹配的 `/dev/dri/renderD*`。不假设节点编号。无固件加载错误、GPU reset 或 IOMMU 故障 |
| 离屏 EGL | 不依赖显示器，在匹配的 render 节点上用 GBM/EGL 创建 OpenGL ES 3.1 或更高版本上下文，绘制已知图案、同步并读回比对。保存 GL_VENDOR、GL_RENDERER、GL_VERSION。渲染器须对应目标 Mali，出现 llvmpipe、softpipe 或其他软件回退即失败 |
| DMA-BUF | 用同一已知格式、stride 和 modifier 从媒体组件导入 EGL，渲染后导出给另一组件，检查同步与像素正确性。多轮申请、使用和释放后，文件描述符数量应回到基线。分别记录导入与导出，CPU 拷贝回退不计通过 |
| 桌面与应用 | 显示通路就绪后分别核对 GNOME 合成、Qt OpenGL 示例和 RViz2 固定场景，记录实际渲染器和显示输出。每个应用须通过硬件渲染且无花屏、崩溃或软件回退。无桌面产品单独报告离屏结果 |
| 实时影响 | 固定散热、电源、频率策略、[CPU 隔离](cm5-realtime.md)、控制周期和时长，比较 GPU 空闲与持续渲染时控制线程的 P99、最大延迟、超期次数、温度和降频。按产品预先给定的时限及超期预算判断。缺少预算时只报告数据 |

## 固件与交付

仅 CM5 的 Panthor 需要下述 CSF 固件。请在下载前阅读并确认接受
[Arm 许可](https://gitlab.com/kernel-firmware/linux-firmware/-/raw/552ed9b8d523588116adf4193bb4a40813bc0fc7/LICENCE.mali_csffw)。
构建端直接获取上游固件和许可，按固定 SHA-256 核验。包内许可位于
`/usr/share/doc/rockchip-gpu-firmware/copyright`。源仓只保存配方。
本地构建授权与公开分发分开处理，未另行审查前请勿发布含该固件的包、镜像或共享缓存。
需要省略固件时，在差分配方显式关闭 GPU。桌面仍包含 Mesa，可能使用软件渲染。

## 差分配方

例如将下列内容保存到 `config/recipes/local-console.yml`。
示例使用简体中文与上海时区，关闭音频和浏览器。两个共享产品默认使用 C.UTF-8 和 UTC。
中文桌面选择简体中文语言包和 CJK 字体，不预装输入法。

```yaml
extends: [../products/full.yml]
system:
  locale: zh_CN.UTF-8
  timezone: Asia/Shanghai
  hostname: lab-robot-03
  network: {enabled: true, mdns: true}
  storage: {expand_root: true}
user:
  name: robot
  autologin: {desktop: true}
  sudo: disabled
ssh:
  enabled: true
  # authorized_keys: [local/operator.pub]
features:
  docker: {user_access: false}
```

```sh
./build.sh show local-console
./build.sh plan local-console
./build.sh build local-console
```

板级配置选择 SoC 和设备树，SoC 提供 GPU 配方，Noble 提供会话和应用包。
`audio` 添加 PipeWire Pulse 与 WirePlumber，`browser` 添加 Epiphany。
二者只适用于图形会话。使用显式安装列表与 APT 的 no-install-recommends，
不依赖桌面元包。CM5 内核包含 framebuffer 控制台，启用本地会话后才向启动项追加
`console=tty0`，串口保持最后一项。禁用整机睡眠，保留显示器节能能力。

### YR7635 MAIN V20

默认 HDMI 路径为 VOP 的 VP0 → HDMI QP → HDPTX → J5600。桌面验收对 r12 起的
DTB 和选择 Panfrost 的桌面检查内核、供电、端点和 TMDS 开关。旧软件桌面保留
原验收范围。当前 RK3576 RT 内核未启用 DRM_FBDEV_EMULATION，不能假定 HDMI
可见 tty1 或内核启动日志。使用串口诊断，图形会话以 DRM/KMS、EDID、1080p60
实际输出及拔插恢复为准。HDMI 输出与 GPU 加速分别验证。eDP 和 DSI 保持关闭。

## 本地开发边界

- 本例为普通用户 `robot` 显式启用桌面自动登录。接触设备就能使用本地会话。
  开发默认授予免密 sudo 和 Docker 组权限，示例单独关闭两项授权。默认无串口自动登录。正式产品请自行配置访问方式，关闭自动登录前先准备好可用入口。
- Netplan 选择 NetworkManager 接管包括以太网在内的设备，直接维护 DNS。共享镜像可自动连接[示例 Wi-Fi](network-access.md)。SSH 禁止 root 登录，支持密码和公钥。请参考[身份配置](identity.md)。
  共享配方在构建时生成登录密钥，在首启时生成主机密钥，私有配方可固定两对密钥并覆盖初始密码。
  只登记外部登录公钥时，通过 `ssh.authorized_keys` 引用本机 `local/*.pub`，私钥留在工作站。
- `system.storage.expand_root` 仅用于整盘镜像。Isar 首启服务从当前根分区反查系统盘，
  仅当该盘分区表最后一项是当前根分区时扩容。请勿把此选项用于自定义映射设备或加密磁盘。
  它不创建交换数据分区，也不搜索其他介质。

## 离线核验

```sh
./build.sh verify "$WIC" --uboot-deb "$UBOOT_DEB" --desktop gnome --autologin robot \
  --network --mdns robot --require libopencv-dev rockchip-gpu-firmware network-manager sshd-regen-keys expand-on-first-boot
```

上例适用于启用自动登录和 Panthor 的 CM5 差分配方。若选择 XFCE，将 `--desktop` 改为 `xfce4`。WIC 与 U-Boot 包须来自相同产品的部署目录。
仅对可信镜像使用 `--network`，此选项用 QEMU 在临时目录运行目标系统的 Netplan 生成器。
离线检查涵盖分区、启动文件、设备树、内核配置、包清单、服务与会话配置。
冷启动、实际 HDMI 输出、键鼠、硬件渲染、远程登录、扩容以及实时延迟均需另行板验。
