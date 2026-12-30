# CM5 相机模块

YR7635 的 [ISP39 候选与 J16、J21 核对结果](full-convergence.md#f8-main-v20-相机)
单独维护。两路传感器默认关闭，以下 CM5 的 ISP30 和模组 IQ 配置仅适用于 CM5。

`minimal` 不含相机模块。`full` 从 [CamIO](https://github.com/horizon105457/camio) 的固定提交构建原生相机组件。独立 ROS 2 相机驱动不在默认产品中。

| 开发仓 | 源码目录 | 交付包 | 职责 |
| --- | --- | --- | --- |
| `camio` | `rockchip/` | `rk-camio-full` | RK3588 完整运行环境元包，不含开发包 |
| `camio` | `api/` | `librkrobot-camera-api3` | 帧与传感器元数据、源接口、媒体设备 udev 规则 |
| `camio` | `api/` | `rkrobot-camera-dev` | 开发头文件、pkg-config 和示例源码 |
| `camio` | `stream/` | `rk-camio` | V4L2 或 SCAM 采集、DMA-BUF 发布 |
| `camio` | `stream/` | `rk-camio-preview` | 默认回环 RTSP，可指定直连地址，按需启动共享编码 |
| `camio` | `scam/` | `rkrobot-scam-source` | 专用 USB 双目与 IMU 源，需要 MPP 解码插件 |
| `camio` | `rga/` | `rk-camio-rga` | RGA3 单目和双目视图缩放、YUY2 转 NV12 |
| `camio` | `rockchip/` | `rk-camio-csi-isp30` | CSI 源、RKAIQ 平台库，独立源码包 |
| `camio` | `unixfd/` | `gstreamer1.0-rkrobot-unixfd` | 独立的 UnixFD 传输插件 |

[相机层](../layers/meta-roboforge-camera/recipes-camera/integration)按源码和平台依赖拆分配方。
`camio.inc` 为原生组件、CSI 和 UnixFD 提供同一个 Git 提交。原生构建先生成仓内 API，
其余目标通过仓内 pkg-config 文件链接，首次构建无需已安装的相机开发包。
UnixFD 配方按固定摘要获取 GStreamer 源码。CamIO 的 `unixfd/prepare.sh` 负责解包和应用补丁，与组件 CI 共用。源码构建需选择含此入口的提交。
私有插件与发行版插件可共存，包内没有转移系统文件的维护脚本。
主包、CSI 和 RGA 的自研部分采用 GPL-3.0-or-later。外部许可和 RKAIQ 链接审核见[发布边界](distribution-boundary.md)。

## 接口维护边界

| 接口 | 声明来源及更新检查 |
| --- | --- |
| 帧与 IMU | CamIO 维护公开头和 ABI 3。YOLO 编译期使用开发包，运行期可选加载，见[推理模块](inference.md#模块源码)。 |
| RKAIQ | ISP30 实现使用厂商头及 decltype 解析函数。头与库从同一份 6.33.0 包取出。CSI 0.1+r13 起，编译头和运行库均要求 >= 6.33.0 且 << 6.33.1~，允许更新打包修订。升级时一起复核 AE 结构及控制调用。 |
| RGA | 插件直接引用官方 ioctl 头，内核提供版本化 ABI，插件还会检查请求大小与驱动版本。内核升级须重新验证，见[驱动兼容性](#rga-驱动兼容性)。 |
| UnixFD | 依赖上游 GStreamer 1.24.2 实现。三个补丁分别处理元数据恢复、缓冲区上限和未归还帧统计。升级时以 prepare.sh 无模糊匹配应用补丁，再测隔离和释放行为。 |

## 产品选择

`full` 只需声明 `camio: {enabled: true}`，默认选择 `rk-camio-full`。
元包由 CSI 源包产出，基础发布程序无需反向依赖板级组件。APT 自动安装采集、预览、RGA、
SCAM、CSI 和它们的运行依赖。开发包 `rkrobot-camera-dev` 按需另选。
仅选开发包、API 动态库或仅在编译期使用 API 时，无需 RKAIQ。只有选择 CSI 或完整元包才安排 RKAIQ 运行库。
MiniCore 选择完整运行环境或独立 CSI 时附加 OV13855 IQ，Base 不附加。
安装不自动开启采集或对外监听。已配置组件与平台软件源时可用 `apt install rk-camio-full`。

只需基础采集时可指定 `install: [rk-camio]`。例如在 `config/recipes/local-cam-check.yml` 使用以下覆盖。

```yaml
extends: [../products/minimal.yml, ../overlays/rk-camio.yml]
modules:
  camio:
    install: [rk-camio]
    inputs: {config: local/example/front.yaml}
```

先准备本地非空 YAML 文件。`inputs.config` 只原样安装到 `/etc/camio/camera.yaml`（root:video，0640），输入内容纳入根文件系统任务校验。可省略此字段沿用包默认配置。普通配置无需标定，不启用采集或网络监听，实例、分辨率及格式由 CamIO 处理。需要 VIO 绑定、标定和网络事件时用原有的 `config_file`，二者互斥。

CamIO 依赖 GLib、yaml-cpp、GStreamer 核心、base 和 good。预览另需
`libgstrtspserver-1.0-0` 和编码插件。默认软件预设使用 `gstreamer1.0-plugins-ugly` 的 x264。
若已选择 `gstreamer1.0-rockchip1`，可通过配置使用 MPP，无需另装 x264。
单装预览包可从已有 UnixFD 端点前台读取。使用配套 systemd 模板时还要安装
`rk-camio`，因为模板依赖它提供的实例 socket。
普通 UVC 设备使用独立配置示例（`camio/stream/uvc.yaml`）。按设备能力选择一个实例。
MJPEG 需要下方 multimedia 和 gstreamer 硬件特性，YUYV 需要在 modules 中选择
`rk-camio-rga`。两者都不依赖 SCAM、ROS 或预览包。命令行按明确指定的格式构建管线。
硬件或驱动不支持时返回错误，无自动软件转码或格式探测。

在已选原生发布的配方中，可追加以下内容启用 SCAM 和预览。

```yaml
features:
  multimedia: {enabled: true}
  gstreamer: {enabled: true, hardware: true}
modules:
  camio: {enabled: true, install: [rk-camio, rkrobot-scam-source, rk-camio-preview]}
```

### 地面站与按需启动

使用 [CamIO 示例](https://github.com/horizon105457/camio/tree/main/stream)准备本地 v3 配置。替换设备、标定和监听地址。每个实例使用独立的 UnixFD 路径，使用前确认所选设备支持指定的格式与帧率。

在派生自 full 的本地配方中，使用 `modules.camio.config_file` 登记配置。要从地面站访问预览，将 `stream.bind_address` 指向[隔离直连网](network-access.md#地面站直连)上的设备地址。RTSP 和可选的 Foxglove Bridge 均为明文且无认证。绑定地址不能验证对端身份。

配置直连监听后，NetworkManager 的 `85-roboforge-station` 根据地址事件管理对应服务。以 `vio` 实例为例，检查 `rk-camio@vio.socket` 和 `rk-camio-preview@vio.service`。验证首个读者接入、最后一个读者退出和网络断开后恢复的行为。

### RGA 驱动兼容性

源码直构通过 `rockchip-rga-ioctl-dev` 获取 librga 1.8.0 的原始 Apache-2.0 头文件。
插件直接调用 /dev/rga。YOLO 的 librga 1.10.6 独立维护。
`rk-camio-rga` 要求 `rockchip-rga-abi (= 1.3.13)`。
板级内核元包仅在已核对的源码提交上提供此能力，并阻止安装未声明约束的旧插件。
基础采集和开发包不要求该能力。APT 拒绝不兼容包后不会自动改选源码。

更新内核、RGA 补丁或驱动配置时，先核对 ioctl、导入结构、单块及双块 NV12 和 YUY2 请求。
按 [F2](full-convergence.md#rga-放行条件) 核对内核元包、插件依赖和运行时版本检查。
软件兼容性通过后可准备验证镜像。实板缩放与缓冲区释放属于 F9 硬件验收。
内核源码提交变化时默认不再提供旧能力。同一提交上的补丁与配置变化需单独审核。

## UnixFD 独立插件

复用 GStreamer 1.24.2 的 UnixFD 源码单独编译 `libgstrkrobotunixfd.so`。
GStreamer 运行库和通用插件继续使用发行版二进制。官方 UnixFD 插件若已安装，
可以与私有元素同时加载。独立插件不携带安装迁移钩子。

- `rkrobotunixfdsink` 只为成功投递的读者各持一份引用。达到上限的读者跳过后续帧，
  有空位后从新帧恢复。发送线程不等待慢读者，也不在定时器到期时强行复用像素。
  `num-clients` 可查看连接数。丢帧策略适合最新图像，不适合要求逐样本完整的 IMU 业务。
- `rkrobotunixfdsrc` 先恢复内存视图再解析元数据。最后一块导入内存释放后才通知发送端。
  外部仍持有内存时，接收管线停止也保留旧连接。真实断连只释放相应端的引用。
  帧的全部读者和本地处理环节都释放引用后，原池才能复用该槽。
- 共享像素只读。使用 `GST_MAP_READ`，写入前深拷贝或分配独立的硬件输出缓冲。
  持有引用直至 GPU、NPU 或编码器等异步读取完成。禁止脱离引用单独保留或转交 FD。
  `GST_MEMORY_FLAG_READONLY` 约束 GStreamer 映射，共享内存 FD 仍可能为 O_RDWR。
  仅允许可信客户端访问私有 socket。外部客户端须先停止读取并释放视图，再断连。
- 优先用 [appsink](https://gstreamer.freedesktop.org/documentation/app/appsink.html)
  的 `max-buffers=1 drop=true enable-last-sample=false` 或下游丢旧帧的
  [queue](https://gstreamer.freedesktop.org/documentation/coreelements/queue.html)。
  这两种机制均不能代替应用释放已拉取的样本。
- 不限制消费者数量。`--max-inflight` 默认每端 3 帧，最小 2 帧。共享同一帧只占一个槽。
  多个读者持有不同帧时，仍可能耗尽上游池。池尺寸由驱动或解码器管理，当前不动态扩容。

## 定向验证

先核对 [RKAIQ 许可](distribution-boundary.md#rkaiq-6330)。仅在有权使用所需输入时构建。使用同一候选的完整可信包集进行检查，记录缺失的测试依赖和跳过项。

```sh
./build.sh build full rk-camio-csi-isp30
./build.sh build full gstreamer-rockchip
```

单包构建会更换工作目录。每次构建后保留所需产物，在独立目录按原 deploy 层级合并同一候选的完整包集。保留相机、CSI 和 UnixFD 对应的 `isar-source/ubuntu-noble` 源包、RGA 接口包、RKAIQ 运行包、MPP 和 GStreamer 插件。QEMU 检查会执行目标代码，用 `RF_ARM64_DEPS` 指定仅含各依赖单一版本的可信 Noble ARM64 包目录。以下示例将合并目录记作 `$DEPLOY`。

```sh
RF_CAMERA_DEBS="${DEPLOY:?}/isar-deb/ubuntu-noble-arm64" ./build.sh test
```

另在板上验证设备枚举、双路采集、元数据、预览按需启动、断连回收与慢读者隔离。
