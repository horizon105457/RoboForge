# 经地面站有线共享或 Wi-Fi 热点上网

选一种可用上游即可。需要固定 SSH 地址时，主机在专用下联网口提供 IPv4 共享，设备保留静态地址，将该主机地址同时用作网关和 DNS。仅接手机或主机热点时，设备作为 Wi-Fi 客户端通过 DHCP 获取地址、网关和 DNS。设备自身的维护 AP 只用于恢复管理。

下例在独立点对点线缆上使用设备 192.168.76.1/24、主机 192.168.76.2/24。按现场替换两端地址及网卡，避开上游、容器、VPN 和维护 AP 网段。共享会提供 DHCP，禁止接入已有 DHCP 的公共网段。专线只接这一台静态设备，避免其他客户端租用同一地址。无需固定地址时设备可直接用 DHCP。

## 主机只需设置一次

先确认主机本身可上网。以 Ubuntu NetworkManager 为例，在主机本地终端检查，LAN 应指向下联网口。

```sh
nmcli device status
LAN=enp3s0
OLD=$(nmcli -g GENERAL.CON-UUID device show "$LAN")
nmcli -g ipv4.method,ipv4.addresses connection show uuid "$OLD"
ip -4 route
sysctl net.ipv4.ip_forward
sudo ss -lunp | grep -E ':(53|67)\b'
```

已有 shared 且地址正确时直接验证设备。若网口未连接，OLD 可能为空，跳过旧连接查询。仅在缺少共享时，在桌面网络设置选择 IPv4「与其他计算机共享」并设置地址，或执行下面的命令。切换连接会中断旧链路，勿在经该口进入的 SSH 内操作。

```sh
sudo nmcli connection add type ethernet ifname "$LAN" con-name rf-share connection.autoconnect no \
  ipv4.method shared ipv4.addresses 192.168.76.2/24 ipv6.method disabled
sudo nmcli connection up id rf-share ifname "$LAN"
```

NetworkManager 负责转发、地址伪装、DHCP 和 DNS。启动失败先查看 NetworkManager 日志及 dnsmasq 可执行文件（Ubuntu 的 dnsmasq-base）、端口占用。设备验证通过后，若要自动恢复共享，可对专用网口执行以下命令，优先级应高于该口原连接。

```sh
sudo nmcli connection modify rf-share connection.autoconnect yes connection.autoconnect-priority 150
```

回退时在主机本地禁用 rf-share 的自动连接并用保存的 OLD 执行 `sudo nmcli connection up uuid "$OLD" ifname "$LAN"`。原本未连接则执行 `sudo nmcli connection down id rf-share`。

## RoboForge 交付

按[单机初始化](identity.md)为 full 创建私有配方。将[示例连接](../config/network/shared-link.yaml)按需合入私有 network.yaml 的 connections，替换同一网口已有条目，保留独立的维护 AP 配置。不用热点时删除 field-uplink，使用时在私有文件中替换 SSID 和密码，权限 0600，勿提交。配方示意如下。

```yaml
extends: [../products/full.yml]
system:
  network:
    nm_network_access:
      config_file: local/rover1/network.yaml
```

[配网模块](network-access.md)在安装和启动时同步站点配置。私有文件整体替换示例。不要将某个站点的网关写入通用 full，也不要为同一接口再部署一套同优先级的原生连接。

## 已运行设备免重刷

以下仅适用于原有静态地址正确、缺少网关和 DNS 且没有其他临时修改的设备。记录原连接，用独立定时器保护远程操作。任一步失败即停止，定时器会重新应用当前连接的已保存配置。此阶段不要切换连接。

```sh
OLD_BOARD=$(nmcli -g GENERAL.CON-UUID device show eth0)
nmcli -g IP4.ADDRESS,IP4.GATEWAY,IP4.DNS device show eth0
sudo systemd-run --unit=rf-share-rollback --on-active=180s --timer-property=AccuracySec=1s \
  /usr/bin/nmcli device reapply eth0 &&
sudo nmcli device modify eth0 ipv4.gateway 192.168.76.2 ipv4.dns 192.168.76.2
```

在 180 秒内从第二个 SSH 验证下节各项。确认路由、解析和 HTTPS 正常后建立独立连接，保留原连接。优先级按现场调整，须高于原配置。已有同名配置时先检查，勿重复创建。

```sh
sudo nmcli connection add type ethernet ifname eth0 con-name station-uplink \
  connection.autoconnect yes connection.autoconnect-priority 150 \
  ipv4.method manual ipv4.addresses 192.168.76.1/24 ipv4.gateway 192.168.76.2 \
  ipv4.dns 192.168.76.2 ipv4.route-metric 100 ipv6.method auto &&
sudo systemctl stop rf-share-rollback.timer
```

再次核对当前路由。新连接在下次正常自动连接时参与选择。Ubuntu 使用 Netplan 时，运行文件可能在 /run，持久文件在 /etc/netplan/90-NM-UUID.yaml（以连接 UUID 替换）。回退时禁用 station-uplink 自动连接，原连接仍活动时执行 `sudo nmcli device reapply eth0`，否则在本地控制台按记录的 UUID 重新激活原连接。

仅接热点时，先打开有外网的热点，主机开热点需具备独立上游或支持并发的无线设备。在设备本地终端设置 WIFI 为无线接口名、SSID 为热点名称，执行 `sudo nmcli --ask device wifi connect "$SSID" ifname "$WIFI"`，交互输入密码。切换无线模式可能断开维护 AP。连接优先级仅决定同一接口选择哪个配置。多网卡同时在线时检查实际默认路由和 metric，有线载波仍在而上游断网时不保证自动切换。可在本地拔掉有线再验热点。

## 验收与定位

在设备分别仅接有线、仅接热点执行，重连后复测。核对默认路由走预期接口，域名能解析，HTTPS 证书验证为 0 且状态正常，对时包计数增加。

```sh
ip -4 route show default
ip -4 route get 1.1.1.1
getent ahostsv4 ubuntu.com
curl -4 -sSI --noproxy '*' --max-time 10 -o /dev/null -w '%{http_code} verify=%{ssl_verify_result}\n' https://ubuntu.com/
timedatectl show -p NTPSynchronized
timedatectl timesync-status
```

- 只有 SSH 可用时，先核对设备网关和 DNS。主机上用 `ip route get 192.168.76.1` 确认回程直达专线，用 `ip route get 1.1.1.1 from 192.168.76.1 iif "$LAN"` 检查转发路径。主机防火墙需允许专线 DNS、按需 DHCP 和受限转发，保留其他隔离规则，不开放公网入站或控制端口。
- TUN 可接管转发流量，curl 的 --noproxy 仅排除应用代理。Fake-IP 解析结果须由对应 TUN 处理，勿写死到设备。确保局域网地址直达。
- HTTPS 可用仍需单独检查 NTP 的 UDP 123 和服务器响应。共享主机无需运行 NTP 服务。系统时间偏差过大时先排查对时，保留 TLS 校验。
