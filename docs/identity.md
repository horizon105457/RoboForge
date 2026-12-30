# 调试身份与设备接管

共享 `minimal` 和 `full` 的主机名、用户名和初始密码均为 `robot`。账号有免密 sudo。
**请在隔离网络上调试。** 公开密码可直接获得管理员权限。私有构建应覆盖密码并限制交付目录的访问权限。

## 两对密钥

| 用途 | 设备端 | 本地交付 |
| --- | --- | --- |
| 登录 | `/etc/ssh/authorized_keys/<用户名>` 只登记公钥 | `login.pub` 和 `private/id_ed25519` |
| 主机身份 | `/etc/ssh/ssh_host_ed25519_key` 及其公钥 | `host.pub` 和 `known_hosts`，不单独导出主机私钥 |

上表的主机公钥与预登记记录仅用于显式 host_key。未指定时使用 Isar 的 sshd-regen-keys 首启生成设备密钥，systemd 建立 machine-id。使用同一份未启动镜像时，登录授权和密码相同，各设备应有独立主机身份。不要克隆已经启动的系统。重刷后首启身份会改变。查询和预取不生成密钥。

| 维护场景 | 配置和首次连接 |
|---|---|
| 自建共享镜像 | 构建生成登录密钥。按设备 IP 或唯一主机名连接，先对照可信控制台的 Ed25519 指纹，再确认首次信任。记录在客户端 ~/.ssh/known_hosts |
| 多设备共用外部公钥 | 派生配方只设置 ssh.authorized_keys，不设置 login_key 和 host_key。管理者保留私钥。每台设备独立确认指纹 |
| 固定设备 | 使用下文 init-local 登记两种密钥。主机指纹跨重刷保持，严格检查交付内的 known_hosts |
| 仅公钥 SSH | 设置 ssh.password_authentication 为 false。交付客户端关闭密码回退，本地控制台仍可用密码。已生成的工作站配置需要同步调整 |

可在设备控制台用 `ssh-keygen -E sha256 -lf /etc/ssh/ssh_host_ed25519_key.pub` 查看指纹。遇到指纹变动应先核对可信控制台，不能忽略警告。RC.1 无 host_key 的旧配方改为首启生成。原有固定密钥无需重建。

## 固定本地身份

在可信工作站上运行以下命令，需要 Python 3、PyYAML 和 OpenSSH 客户端。

```sh
./build.sh init-local full lab-03 --user operator
./build.sh prepare local-lab-03
./build.sh show local-lab-03
./build.sh plan local-lab-03
```

`init-local` 一次生成两对固定密钥和随机初始密码。加 `--password` 可交互设置密码。
`--hostname` 可覆盖默认的设备名，`--board` 可选择[独立 BSP](cloud-sources.md#optional-bsp-layer)。
设备名和主机名由小写字母、数字或中划线组成，首尾为字母或数字，最长 63 个字符，不带 `.local`。
同名配方、设备目录或客户端目录已存在时拒绝覆盖。重建时继续选择 `local-lab-03`，无需再次初始化。

| 位置 | 内容 |
| --- | --- |
| `config/recipes/local-lab-03.yml` | 继承父产品，保存主机名、用户名、明文初始密码和站点引用。 |
| `local/lab-03/` | `login.key`、`host.key` 及各自同名的 `.pub` 文件。[network.yaml](network-access.md) 含恢复热点名称和每次初始化独立随机生成的口令，可追加普通连接。 |
| `~/.roboforge/lab-03/` | 工作站客户端配置、指纹与独立的 `known_hosts`，引用本地登录密钥。 |

新建设备目录权限为 0700，私有文件和配方为 0600。手改用户名、主机名或移动工作区后，同步更新工作站客户端配置。
每次交付中的客户端配置按当前配方生成。请勿把站点文件、构建现场、交付目录或私钥提交、公开或写入日志。

也可以直接在本地配方中登记专用文件。以下只演示身份字段。

```yaml
extends: [../products/full.yml]
system:
  hostname: lab-03
user:
  name: operator
  password: "replace-this-example"
ssh:
  login_key: local/lab-03/login.key
  host_key: local/lab-03/host.key
```

两项可以独立指定。每个 `.key` 需要对应的 `.key.pub`，使用权限 0600 的无口令 Ed25519 私钥。
构建时核对配对关系，拒绝将主机密钥兼作登录密钥。只登记一对时，缺少登录密钥时按登录规则处理，缺少主机密钥时首启生成。
`ssh.client_alias` 默认采用主机名，初始化工具使用设备名。可用 `--host-key /path/to/board.key` 导入固定主机身份。

**仅登记登录公钥时保留原工作站私钥。** 例如已有个人密钥时使用以下命令。

```sh
./build.sh init-local minimal lab-04 --authorized-key "$HOME/.ssh/operator.pub"
./build.sh prepare local-lab-04
```

这会登记 `ssh.authorized_keys`，对应的私钥由操作者保管。没有 `ssh.login_key` 且公钥列表非空时，
不生成额外登录密钥，交付目录也不带私钥。此时使用 SSH 代理、原工作站密钥或 `-i /path/to/key`。
若同时指定 `ssh.login_key`，列表中的 Ed25519 或 RSA 公钥作为附加授权。

## 随 Wic 交付的 SSH 文件

从可信的[交付目录](directories.md)读取 `LOGIN.txt`。以 `lab-03` 为例，在该目录内执行以下命令。
前两条用于离线检查，仅在设备可达且允许连接后执行最后一条。

```sh
sha256sum -c SHA256SUMS
ssh -G -F ./ssh_config lab-03
ssh -F ./ssh_config lab-03
```

共享配方将别名换成 `robot`。默认连接 `<主机名>.local`，可在别名前加 `-o HostName=设备IP`。
默认优先尝试公钥，再尝试密码。fingerprints.txt 只记录构建时已知的指纹。
换工作站时保留相对目录结构和权限。遇到指纹变化时先通过可信控制台核实设备与构建版本。
交付文件不另存明文密码。工作站也可使用 `ssh -F "$HOME/.roboforge/lab-03/ssh_config" lab-03`。

## 密码和提权

SSH 默认同时接受密码和公钥，禁止 root 登录。手写配方未覆盖密码时仍继承公开值，数字密码也要加引号。
本地密码随同一配方重建复用。构建元数据只记录来源路径。安装阶段通过标准输入将账号和密码传给目标系统的
`chpasswd`，由 PAM 生成系统密码哈希。旧 `user.password_file` 仍可引用 `local/*.hash`，
子配方可覆盖父配方的任一形式，同一层不得同时写两项。新建单机配方使用密码 sudo，full 默认不加入 Docker 组。旧配方不自动更新，请复核继承权限和恢复口令。
桌面、串口和文本控制台的自动登录仍由 `user.autologin` 分开控制。

## 管理员接管

1. 先在可信网络或物理控制台创建管理员自己的入口，另开一个会话确认能登录及提权。保留现有会话直到完成核验。
2. 使用 `passwd` 修改初始密码。撤销 `/etc/ssh/authorized_keys/<用户名>` 中的调试公钥，更换恢复热点口令并复查其他授权账号。
3. 逐台核对主机指纹。发现镜像克隆了已初始化身份时，重新从未启动的镜像部署，核对新指纹并更新管理员的信任记录。
4. 按部署场景关闭串口及桌面自动登录，复核免密 sudo、Docker 组和 SSH 密码策略。验证新入口有效、旧入口失效后再接入正式网络。
5. 重刷开发镜像会恢复镜像内的初始授权，端侧接管操作需要重新执行。

## 离线检查

对新版交付目录执行 `./build.sh verify "$d/image.wic"` 时，核验器会根据交付清单检查 SSH 密码策略、登录公钥和主机身份模式。
固定身份额外提供 `--host-public-key local/lab-03/host.key.pub` 可与独立登记的主机公钥比对。
单机还可加 `--access operator local/lab-03/login.key.pub --mdns lab-03` 核对维护包、站点配置权限和主机名。
旧镜像仍按原有参数核验。离线检查不导出主机私钥，也无法验证实际登录。
