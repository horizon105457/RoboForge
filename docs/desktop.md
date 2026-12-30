# CM5 本地控制台与桌面

minimal 默认无桌面。full 默认启用 GNOME、Xorg 和 GPU。私有差分可选 `features.desktop.mode` 为 `none`、`cli`、`xfce4` 或 `gnome`。
cli 使用 HDMI tty1，XFCE 使用 LightDM，GNOME 使用 GDM，图形会话使用 Xorg。共享配方默认关闭自动登录，带有公开的开发密码。请在[单机配方](identity.md)覆盖。

full 只显式选择 GDM、GNOME Shell、会话服务、设置、终端、文件管理器、文本编辑器和密钥环等必要组件。
不安装完整 ubuntu-desktop 元包，关闭推荐包、桌面动画和打印通知，默认不选浏览器及额外音频服务。
保留 GNOME 控制中心用于开发调试。未实测桌面空闲内存、启动时间及图形加速效果。
中文语言包和 CJK 字体由本地 locale 触发。

## 固件与交付

full 通过 `features.gpu.enabled` 选择固件、Mesa 和渲染组。请在下载前阅读并确认接受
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
不依赖桌面元包。共享内核包含 framebuffer 控制台，启用本地会话后才向启动项追加
`console=tty0`，串口保持最后一项。禁用整机睡眠，保留显示器节能能力。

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

若选择 XFCE，将 `--desktop` 改为 `xfce4`。WIC 与 U-Boot 包须来自相同产品的部署目录。
仅对可信镜像使用 `--network`，此选项用 QEMU 在临时目录运行目标系统的 Netplan 生成器。
离线检查涵盖分区、启动文件、设备树、内核配置、包清单、服务与会话配置。
冷启动、实际 HDMI 输出、键鼠、硬件渲染、远程登录、扩容以及实时延迟均需另行板验。
