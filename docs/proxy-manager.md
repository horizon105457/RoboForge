# 目标系统代理管理

两个共享产品从 [proxy-manager Release](https://github.com/horizon105457/proxy-manager/releases)
安装同一份 MIT 许可的 all.deb。默认关闭。交互式 Bash 登录时自动提供快捷函数。
镜像构建和宿主机不读取板端代理设置。
单机镜像可通过 [modules.proxy-manager.config_file](modules.md#site-configuration)
预置代理主机与端口。此项不启动本机代理服务，也不打开 APT 或 Docker 代理。

## 使用

将示例地址替换为设备可达的 HTTP 代理，不要提供账号或口令。回环地址只适合设备本机的代理。
在新登录的 Bash 中执行下列命令。已打开的终端或非登录 Bash 可先执行 `. /usr/share/rkrobot/proxy-shell.sh`。

```bash
sudo proxy-manager config set-endpoint proxy.invalid 7890
proxy_on
proxy_state
proxy_off
```

- 默认仅设置当前 Bash 的环境变量。HTTP/HTTPS Git 可以继承它们，工具不会写入 Git 配置。SSH 不受影响。
  关闭时恢复开启前的环境变量，保留后来手动修改的值。Shell 和 Docker 默认绕过回环与 .local。
- `proxy_on apt` 和 `proxy_off apt` 单独管理整机 APT。要让日常开关同时控制 APT，
  在 `/etc/proxy-manager/proxy-manager.conf` 中设置 `targets = shell,apt`，运行 `proxy-manager config check`。
- `proxy_on docker` 和 `proxy_off docker` 管理本机系统 Docker 服务和当前用户新建的容器与构建。
  服务配置变更后，需择时执行 `sudo systemctl daemon-reload` 并重启 Docker，可能中断业务。
  桥接容器应使用可达地址，详见[模块说明](https://github.com/horizon105457/proxy-manager/blob/v0.2.0/README.md)。
- APT 与 Docker 设置会跨会话保留。`proxy_state` 检查各项配置，不测试网络连通性。
  卸载前在使用过的账户和终端中执行 `proxy_off --full`。关闭或卸载不会改变已有进程的环境。

## 构建

[通用发行配方](../layers/meta-roboforge-modules/classes-recipe/roboforge-binary.bbclass)
使用 Isar 的 dpkg-prebuilt 校验固定 SHA-256 后，将 Release 原包放入本地 APT 仓库。
使用 `./build.sh prepare minimal --refresh proxy-manager` 刷新共享发行缓存。`src/proxy-manager` 是独立开发仓，不参与镜像取源。

```sh
./build.sh build minimal proxy-manager
RF_PROXY_DEB=build/tmp/deploy/isar-deb/ubuntu-noble-arm64/proxy-manager/proxy-manager_0.2.0_all.deb ./build.sh test
```

实板验收仍需验证登录快捷函数、HTTP/HTTPS Git、APT 请求、Docker 拉取与新容器访问，以及关闭后的恢复。
