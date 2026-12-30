# CM5 网络接入与失联恢复

[最小产品](../config/products/minimal.yml)启用 NetworkManager、Wi-Fi、mDNS 和
`nm-network-access`。`full` 继承这些设置。mDNS 使用系统主机名加
`.local`，不参与连接判断。共享镜像使用[公开开发密码](identity.md)并开启免密 sudo，请仅在隔离网络上调试。

## 共享镜像首次联网

在手机或路由器上创建 WPA2-Personal 热点，SSID 为 `RoboForge-Setup`，密码为 `RoboForge123`。
这是供设备主动接入的外部 Wi-Fi。设备失联时创建的维护 AP 默认名为 `RoboForge-robot`，固定密码为 `12345678`。
若设备已经启动维护 AP，先从本地控制台执行 `sudo nm-network-access reset` 或在外部热点就绪后重启。

[示例文件](../config/network/example.yaml)显式启用自动连接，优先级为 -100，低于新建普通连接的默认值 0。
[NetworkManager 的自动连接优先级](https://networkmanager.pages.freedesktop.org/NetworkManager/NetworkManager/nm-settings-nmcli.html)
只在同一网卡选择可用连接时生效，已连接的 Wi-Fi 不会因更高优先级的热点出现而自动切换。
以太网和无线网卡可同时联网。该优先级不决定跨网卡的默认路由。

## 自动校时

`system.network.time_sync` 启用 systemd-timesyncd。制镜时写入
`/etc/systemd/timesyncd.conf.d/60-roboforge.conf`，将 `PollIntervalMaxSec` 设为 256 秒。
这一上限缩短[时源耗尽后的轮询退避](https://github.com/systemd/systemd/blob/v255/src/timesync/timesyncd-manager.c#L777-L787)，
也会增加稳定联网时的轮询频率。它不保证在指定时间内同步。保留发行版时源和上次同步时间的持久化机制。
仅直连地面站、DNS 返回不可达地址或 UDP 123 被阻断时，需另行提供可达时源。
HTTP 代理不提供 NTP。检查 `timedatectl timesync-status`、`timedatectl show -p NTPSynchronized`
及 `journalctl -b -u systemd-timesyncd -o short-monotonic`。时钟错误时先核对授时，再检查 TLS。

共享产品 `minimal` 默认启用网络校时，`full` 继承该设置。关闭 `system.network.enabled`
时同步开关也会关闭。可单独设置 `system.network.time_sync: false` 保留网络而关闭自动校时。
这项服务按后台方式运行，启动完成不代表时钟已经同步。

### 仅有地面站直连时

静态直连可以正常使用 SSH，但不会自动让地面站提供授时服务。先在设备上检查：

```sh
systemctl is-enabled systemd-timesyncd.service
systemctl is-active systemd-timesyncd.service
timedatectl show -p NTPSynchronized
timedatectl show-timesync -p LinkNTPServers -p SystemNTPServers -p FallbackNTPServers -p ServerName -p ServerAddress
timedatectl timesync-status
ip route show default
ip -6 route show default
```

如果只有发行版的回退时源、没有通往该时源的路由且收包数为零，服务即便处于 active 也无法完成校时。
时源为域名时，先用 `getent ahosts` 查询该域名，再用 `ip route get` 查询返回的地址。
同网段受信任的 NTP 服务器无需默认路由。单纯能 ping 通设备无法证明 UDP 123 有响应。

可恢复有 DNS 和 UDP 123 出站及回包能力的网络，或由站点管理员在独立的
`/etc/systemd/timesyncd.conf.d/80-site.conf` 的 `[Time]` 段通过 `NTP=` 指定已经核实的授时服务器。
不要将默认网关或任意直连电脑自动设为时源。大幅校时可能跳变系统时间，宜在编译、录制及控制任务停止后操作。
验收时核对实际选中的地址、近期有效响应与 `NTPSynchronized=yes`，并在断网重连后复查。
若源文件时间戳曾超前，校时后在新工作树进行干净构建，避免沿用失效的增量依赖。

### 离线恢复与一次性校时

Ubuntu Noble 的 systemd 255 默认 `ConnectionRetrySec=30`，限制尝试下一台服务器的最短间隔。
`SaveIntervalSec=60` 使服务在缺少近期同步时周期性保存本机时间。
两项保留发行版默认值。缩短前者不能建立缺失的路由，缩短后者会增加写盘次数。
`PollIntervalMaxSec=256` 限制正常轮询退避，不能作为恢复时限。

在没有可靠 RTC 的设备上，可用 `stat -c %y /var/lib/systemd/timesync/clock` 检查保存时间。
重启时，服务可按该文件的修改时间向前校正过早的时钟，无法补偿断电时长。
可在维护窗口断开外网、间隔至少一个保存周期复查修改时间，另在获准的离线重启后
复查服务状态、启动日志与时钟下界。恢复联网后核查来源及同步结果。
文件时间推进本身不证明收到了 NTP 响应。

只有直连网络且没有 NTP 时源时，已核验两端身份并获准修改设备时间的操作者可做一次性粗校时。
先确认地面站时钟可信、设备没有正在运行的控制、采集或编译任务，并确认当前没有有效授时。
在交付目录设置 `TARGET` 为已登记 SSH 别名，使用经过核验的主机密钥。
仅在具备非交互式执行目标机 date 的权限时运行以下命令，不要为此放宽权限或关闭主机密钥检查。

```sh
timedatectl show -p NTPSynchronized
ssh -F ./ssh_config -o StrictHostKeyChecking=yes -o BatchMode=yes "$TARGET" 'hostname && date -u'
```

确认上一步显示的设备和偏差，再从可信地面站发送一次 UTC 时间。指令使用 SSH 标准输入传递秒数，
保留 timesyncd 的启用状态。连接建立和命令执行会引入延迟，该命令仅适合恢复粗略日历时间。

```sh
date -u +%s | ssh -F ./ssh_config -o StrictHostKeyChecking=yes -o BatchMode=yes "$TARGET" '
    read -r t || exit 1
    case "$t" in ""|*[!0-9]*) exit 1 ;; esac
    sudo -n date -u --set="@$t" && date -u
'
date -u
```

校时后再次确认服务仍启用，并等待时钟记录更新。后续外网恢复时仍需检查实际 NTP 应答。
若主机本身的时间无法核实，请先建立可信时源。不要自动从任意 SSH 会话同步或在每次启动时强制校时。

## 调试网络边界

公开凭据可由任何人使用，附近同名热点也可能被选中。正式部署前请替换示例，撤销系统内已登记的示例连接并更换登录凭据。

## 为镜像选择网络

先按[单机初始化](identity.md)执行 `./build.sh init-local minimal rover1`。
生成的 `config/recipes/local-rover1.yml` 已引用 `local/rover1/network.yaml`。
自行编写私有配方时，网络部分只需引用同一个文件。

```yaml
extends: [../products/minimal.yml]
system:
  network:
    nm_network_access:
      config_file: local/rover1/network.yaml
```

制镜时[安装步骤](../layers/meta-roboforge-products/recipes-core/images/session.inc)把文件原样安装为
`/etc/nm-network-access/conf.d/90-site.yaml`，所有者为 root，权限为 0600。
变更文件内容会影响根文件系统任务签名。请保护站点文件、缓存和个性化镜像。
启用模块的配方先安装[维护热点默认值](../config/network/recovery.yaml)为同目录下的 `50-recovery.yaml`，权限 0600。
`90-site.yaml` 最多一份。手写配方省略 `config_file` 会继承父产品的示例，指定私有路径则整体替换示例。
`init-local` 自动选用单机文件，写入 `RoboForge-<设备名>` 和独立随机口令，后续构建复用。已有单机文件不会自动更新。要覆盖密码，编辑站点文件里的
`ap.auth.psk`，纯数字也要加引号。显式设 `config_file: null` 可跳过示例连接，保留固定维护热点。

以下片段可加到初始化生成的站点 YAML 中，保留已有的设备专用 ap 段。
示例均为占位数据，部署前在本机私下替换。

```yaml
connections:
  lab:
    type: wifi
    ssid: Example-Lab
    autoconnect_priority: 100
    auth: {mode: wpa-psk, psk: "<replace-locally>"}
  field:
    type: wifi
    ssid: Example-Field
    autoconnect_priority: 50
    auth: {mode: wpa-psk, psk: "<replace-locally>"}
  wired:
    type: ethernet
    ipv4: {method: auto}
```

模块读取 [defaults.yaml](https://github.com/horizon105457/nm-network-access/blob/v0.2.0/defaults.yaml)，
再按文件名顺序合并 conf.d 下的私有 YAML。映射逐项覆盖，列表和 auth 整项替换。
Wi-Fi 支持 wpa-psk 和显式 open，热点仅支持 wpa-psk。
普通连接默认 autoconnect 为 true、优先级为 0，支持指定 interface 及静态 IPv4。

如需直接安装原生 keyfile，使用 `system.network.networkmanager.profiles`，例如
`[local/lan.nmconnection]`。它与模块开关独立，文件名需唯一，两种入口请使用不同的连接名。
关闭 `system.network.nm_network_access.enabled`、网络总开关或 Wi-Fi 会停用模块并跳过公开示例。
若已指定私有配置，停用时应同时将 `config_file` 设为 `null`。

### Wi-Fi 省电

需要低延迟的单机配方可覆盖 NetworkManager 的无线连接默认值。

```yaml
system:
  network:
    networkmanager:
      wifi_powersave: disable
```

共享产品使用 `default`，沿用发行版设置。`disable` 和 `enable` 分别映射到
[NetworkManager 的 2 和 3](https://networkmanager.dev/docs/api/latest/settings-802-11-wireless.html)，
仅允许在网络和 Wi-Fi 均启用时指定。连接自身显式指定的省电值优先。
关闭省电可能增加功耗，需按使用场景选择。

制镜时写入 `/etc/NetworkManager/conf.d/zz-roboforge-wifi.conf`，
使其排在 Ubuntu 的 `default-wifi-powersave-on.conf` 后面。构建时检查
`NetworkManager --print-config` 合并值，交付核验检查文件内容。仅重读全局配置
可能不会改变现有连接。在有独立管理链路时重新激活无线连接，
用 `iw dev IFACE get power_save` 核对驱动状态。分别记录启用和关闭省电时的延迟及功耗。

### 地面站直连

以下配置仅用于隔离通信。需要经主机访问外网或使用手机热点时，参见[共享上网指南](host-sharing.md)。

专用点对点链路可将上例的 `wired` 条目替换为以下配置。地址仅作示例，两端选用与 Wi-Fi、VPN 和维护 AP 不重叠的网段。

```yaml
connections:
  wired:
    type: ethernet
    autoconnect: true
    autoconnect_priority: 100
    ipv4: {method: manual, address: 192.0.2.1/24}
```

地面站网口取同网段另一个地址，示例为 `192.0.2.2/24`。两端均不配置 IPv4 网关或 DNS，
通信程序直接使用对端有线地址。当前模块保留 IPv6 自动配置。地面站直连接口不应发布默认路由。
保留链路自协商，实测速率、双工、收发错误与丢包。分别在空载和业务负载下核对往返延迟、抖动及掉线重连。
固定地址可省去 DHCP 协商，带宽和时延仍取决于链路与负载。即使地面站应用没有响应，已激活的有线连接也会抑制维护 AP。

## 同步与回退

- `nm-network-config.service` 是一次性服务。在线安装时由 Debian 服务钩子启动，此后每次开机执行。
  离线构建 rootfs 时无需运行 NM，也没有“已导入”标记。配置变更后可运行
  `sudo nm-network-access check` 检查，运行 `sudo nm-network-access import` 立即同步。
- 每条声明按连接名创建或更新，唯一同类型连接复用 UUID，按声明整体替换其设置。
  模块以 0600 原子写入 keyfile 后调用 [nmcli connection load](https://networkmanager.dev/docs/api/latest/nmcli.html)，
  口令不进入命令行。同名多条、类型冲突或无效条目报错并继续处理其他条目。
  加载失败时恢复原文件。删除声明或设置 enabled 为 false 都保留 NM 已登记的连接。当前会话可能要重新连接才能使用新设置。
- `nm-network-access.service` 独立运行。默认每 30 秒检查一次，连续 10 次失联后尝试建立临时 AP。
  服务启动后等待第一个完整周期。仅查询 NM 设备状态，任一以太网或普通 Wi-Fi 已激活即清零。
  不检查互联网、默认路由或 IPv4 地址。NM 不可用、无线网卡缺失、未受管或不可用时清零并抑制回退。
  接口正在连接时允许计数达到上限，等空闲再操作。启动 AP 失败后下一周期再试。
- 维护 AP 保持到人工关闭或 reset。无主动扫描，也不会因后来插入网线而中断维护。
  `sudo nm-network-access reset` 唤醒守护进程，**会切断指定无线网卡当前的 AP 或普通 Wi-Fi 会话**。
  不改以太网。恢复设备自动连接后由 NM 按优先级重选，原连接也可能再次当选。
  请求返回只表示信号已发送。服务重新等待完整的回退窗口。计数保存在内存，重启服务清零。

维护热点默认网关为 `10.42.0.1`，可覆盖 ap.ipv4.address。多网卡时用 ap.interface 指定维护接口。
为维护热点保留专用 SSID，普通网络请避开该名称。独立 deb 仍会创建内部备用身份文件
`/var/lib/nm-network-access/recovery.yaml`。RoboForge 镜像中的固定配置会覆盖其中的名称和密码，
实际接入请以 `50-recovery.yaml` 和 `90-site.yaml` 合并结果为准。
修改回退参数后重启 `nm-network-access.service`，可用
`journalctl -u nm-network-config -u nm-network-access` 检查两个服务。

## 版本与验收

准备阶段从 [Release](https://github.com/horizon105457/nm-network-access/releases) 获取发行包及摘要。
[通用发行配方](../layers/meta-roboforge-modules/classes-recipe/roboforge-binary.bbclass)通过 BitBake 校验 SHA-256 后，把原包导入本地
isar-apt，两个共享产品均由 APT 安装。镜像继续独立安装 90-site.yaml。
本地 `src/nm-network-access` 只用于模块开发，不需要额外的 Git 取源镜像。

执行 `./build.sh prepare minimal --refresh nm-network-access` 刷新共享缓存。共享产品仍使用注册表固定的版本和摘要。
可按以下方式验收当前版本。

```sh
./build.sh build minimal nm-network-access
RF_NETWORK_DEB=build/tmp/deploy/isar-deb/ubuntu-noble-arm64/nm-network-access/nm-network-access_0.2.0_all.deb ./build.sh test
```

