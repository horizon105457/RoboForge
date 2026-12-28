# CM5 的 RKNN 与 RKLLM 推理

## 交付边界

| 选择 | 用途 | 当前状态 |
| --- | --- | --- |
| [minimal](../config/products/minimal.yml) | 板级与维护 | 不安装推理应用和运行库 |
| [full](../config/products/full.yml) | 摄像头、媒体、NPU 运行库、YOLO 和 LLM | 默认不带模型 |
| 本地配方 | 叠加应用、模型和站点设置 | 需私有差分选择模型和参数 |

平台提供 [NPU 开关](../layers/meta-roboforge-rockchip/conf/features/npu.inc)，产品选择
[推理模块](../config/overlays/inference.yml)。普通产品不拉取模型，开发包也不随运行库安装。
RKNN 2.5.0 使用[官方固定提交](https://github.com/airockchip/rknn-toolkit2/tree/2c723177a94fac65cbc036d722907ddbc91980cf)，由 BitBake Git Fetcher 获取。请先审阅并接受该版本许可。YOLO 需要用 2.5.0 工具重新转换旧模型，不能仅改清单。RKLLM 保持 1.2.3。

### 设备访问

[Rockchip 访问配方](../layers/meta-roboforge-rockchip/recipes-npu/access/rockchip-npu-access_0.1.bb)
使用 Isar 的 dpkg-raw 从层内文件生成 `rockchip-npu-access`。访问包由芯片层直接维护，
无需独立 Git 仓。启用 NPU 时引入该包。YOLO 和文本服务也分别声明对它的 Debian 依赖，
两者互不依赖。权限包没有常驻进程，依赖 adduser、udev 和 python3，不拉取任一推理运行库。

安装时创建 `rknpu` 组。udev 按 RKNPU 驱动匹配 DRM 的 card 和 renderD 节点，
设置为 root:rknpu 和 0660，不固定卡号。两个服务通过 SupplementaryGroups 获取权限。
访问包不分配 NPU 核心。诊断工具 `rkrobot-npu-info --json` 通过 dpkg-query 查询运行库，
`runtime_versions` 按 Debian 包名报告 RKNN 与 RKLLM 的已安装版本，缺失项为 null。
无对应 DRM 设备时命令返回 1，仍输出诊断信息。内核负载数据仅在 debugfs 可读时提供。

### RK3588 平台模块

[rkrobot-yolo](https://github.com/horizon105457/rkrobot-yolo) 和 [rkrobot-llm](https://github.com/horizon105457/rkrobot-llm) 分别封装 RKNN 检测与 RKLLM 文本推理。两个独立上游各自维护运行程序、模型转换工具、软件包与服务契约。平台层提供驱动、运行库和 NPU 权限。产品在本地配方选择模块、模型、输入、参数和服务启用策略，业务处理由产品实现。

两个模块独立选用。启用 NPU 不会自动选择推理模块。full 安装两个运行包，默认不提供模型或启动推理服务。minimal 不安装两者。

### 模块源码

见[取源说明](cloud-sources.md)。YOLO 和 LLM 通过通用 Debian 模板从固定 Git 提交构建。工作树修改不会进入 Isar。

YOLO 0.2.5 候选从 CamIO 的 `rkrobot-camera-dev` 读取帧、传感器和 IMU 类型及函数签名。直构需启用相机层并选择 CamIO 提供开发包。BitBake 用 DEPENDS 排序，Debian Build-Depends 要求开发包及 ABI 3。源码提供者会一并构建 CamIO 主源码包、UnixFD 和 RGA 开发头，单独构建 YOLO 无需 CSI 后端。仅使用开发接口不再构建或安装 RKAIQ。

YOLO deb 不要求安装 CamIO。程序按 SONAME 可选加载 `librkrobot-camera-api.so.3`，库缺失时仍可读取普通 GStreamer 输入。变更不兼容的接口需在 CamIO 升级 SONAME，复核消费者后重新构建发行。BitBake 不会重编译已发布的 deb。

## 构建时选择

转换工具由各自仓库的 `host/convert.py` 在主机独立运行，使用说明见仓库的
`host/README.md`。本地工具修改需在对应仓库发布后才可从远端取得。构建镜像无需安装转换工具。
YOLO 的可交付输入为静态稠密检测头 ONNX 转换出的 FP16 RKNN。当前解码器检查原生 FP16
输入输出，INT8 实验只生成候选记录。LLM 使用本地 Hugging Face 模型和校准语料生成单核 W8A8
文本模型。视觉编码器、原始权重、语料、训练工具和转换工具均不加入运行包。

仅将含 `manifest.json`、成品模型和 `NOTICE` 的目录交给配方。模型版本包含清单摘要。
离线 `verify` 对已装模型包自动核验版本、平台、运行库标记、声明文件和模型字节数及 SHA-256。
这一检查不运行推理服务。标定文件与模型可在[同一个本地配方](directories.md#单机资产登记)中登记。

以下为私有产品示例。准备本地文件后可放在 config/recipes/local-robot-ai.yml。
两个模型包可以分别省略。省略 config 时沿用应用 deb 中的设置，省略模型时可在运行时指定目录。

```yaml
extends: [../products/full.yml]
modules:
  rkrobot-yolo:
    inputs: {config: local/site/yolo.yaml}
  rkrobot-llm:
    inputs: {config: local/site/llm.yaml}
native:
  rkrobot-yolo-model:
    inputs: {bundle: local/models/yolo26n}
  rkrobot-llm-model:
    inputs: {bundle: local/models/qwen3-text}
```

输入路径相对于 RoboForge 根目录。站点设置通过推理层的镜像后处理覆盖目标系统
/etc 下的对应配置，保持应用 deb 一致。配置文件使用 0644，不放凭据。
配置内容参与 rootfs 输入校验。`./build.sh show PRODUCT roboforge-rootfs` 中的
`RF_INFERENCE_CONFIG_APPS` 只列出已选配置覆盖的应用名。整盘验收使用
`--require-config rkrobot-yolo` 核对实际配置与交付清单摘要。模型包由原生
dpkg-raw 生成，仅纳入 manifest.json、指定权重和 NOTICE。NOTICE 应保留模型来源、
适用许可和转换说明。打包时从清单读取正整数 revision，每次改变模型、标签或声明都递增。
安装目录为 /usr/share/roboforge/models/yolo 和 /usr/share/roboforge/models/llm。
清单中的 bytes 与 sha256 对应实际权重字节数和小写 SHA256，摘要只能校验完整性。
下列示例中的占位符需替换成真实值。

```json
{"revision":1,"model":"detector","platform":"rk3588","runtime":"2.5.0","dtype":"fp16",
 "npu_cores":1,"format":"xywh-class-scores","labels":["object"],
 "artifacts":{"model.rknn":{"bytes":1,"sha256":"REPLACE"}}}
```

```json
{"revision":1,"model":"text","platform":"rk3588","runtime":"1.2.3","dtype":"w8a8",
 "npu_cores":1,"artifacts":{"model.rkllm":{"bytes":1,"sha256":"REPLACE"}}}
```

## 运行与回退

服务安装后默认停用。管理员可将可信模型分别放入只读的版本目录，保留上一版。
校验通过后修改配置，重启对应服务，再执行一次真实请求。若初始化或请求失败，恢复旧目录和
旧参数并再次启动。检查文件不会初始化 NPU。升级期间不得原位覆盖正在校验或使用的权重。
以下为端侧验证示例。

```sh
rkrobot-npu-info
rkrobot-yolo --check --model-dir /srv/models/yolo/release2
rkrobot-llm --check --model-dir /srv/models/llm/release2
```

YOLO 的 /etc/rkrobot-yolo/config.yaml 配置 model.directory、core、conf、iou，
input.view、input.frame_stride 和 input.pipeline。先用模型尺寸的 P6 RGB 图片执行
`rkrobot-yolo --image sample.ppm`。输入为 640x416 或 640x640，NHWC FP16，RGB 归一化至
[0,1]。要求单路 FP16 输出 [1,4+C,N]，前四行为像素单位中心坐标和宽高，
其余为各类概率，标签依转换顺序排列，N 来自 8、16、32 三层步长。其它头部布局需要对应解码器。

### VIO 左目检测

视频输入统一使用 GStreamer。指定可信管线片段，程序在末尾接入 appsink。默认管线为空。
CM5 产品单独选择 CamIO，YOLO 编译需要 CamIO 开发包，普通输入在运行时不要求加载相机库。普通管线和 CamIO 示例分别如下。

```sh
rkrobot-yolo --pipeline 'v4l2src device=/dev/video0 io-mode=dmabuf ! video/x-raw,format=NV12'
rkrobot-yolo --pipeline 'rkrobotunixfdsrc socket-path=/run/camio/front/video.sock'
taskset -c 5 rkrobot-yolo --pipeline 'rkrobotunixfdsrc socket-path=/run/camio/vio/video.sock' --view left --frame-stride 2
```

后两条需要[相机服务](camera.md)与对应插件。仅接 USB VIO 的台架可将第三条的参数写进
`modules.rkrobot-yolo.inputs.config` 引用的本地 YAML，保留已选的 `model` 段。

```yaml
input:
  pipeline: "rkrobotunixfdsrc socket-path=/run/camio/vio/video.sock"
  view: left
  frame_stride: 2
```

### 文本服务

文本服务使用 /etc/rkrobot-llm/config.yaml，支持 model_dir、context_length、max_new_tokens、
temperature、top_p、top_k、repeat_penalty 和 cpu_cores。采用 ChatML 文本提示格式。
npu_cores 表示转换时的核数，cpu_cores 仅选择 CPU 工作线程。一次一个请求，每次清理 KV 缓存。
请求收发超时不会取消正在运行的生成。没有 TCP 监听、视觉输入或流式输出。
启动 rkrobot-llm.service 后，rkrobot-llm 组成员通过 /run/rkrobot/llm/llm.sock 访问
GET /health、GET /v1/models 及 POST /v1/chat/completions。
可执行 `rkrobot-llm-demo status` 和 `rkrobot-llm-demo chat "Hello"`。
停止服务可释放模型。量化、输入输出形状和转换用核数变化需要重新转换模型。

## 验证范围

确认[许可](distribution-boundary.md)后按需构建。测试使用同一候选的可信包集，记录缺失依赖和跳过项。

```sh
./build.sh build full rkrobot-yolo
./build.sh build full rkrobot-llm
```

单包构建会更换工作目录。每次构建后保留所需产物，在独立目录按原 deploy 层级合并同一候选的完整包集。收集 RKNN、RKLLM 和 librga 开发包、运行包、NPU 权限包、两个应用和 CamIO API。依赖明细见[包测试](../tests/test_inference.py)。以下示例将合并目录记作 `$DEPLOY`。

```sh
d="${DEPLOY:?}/isar-deb/ubuntu-noble-arm64"
RF_NPU_DEBS="$d" RF_INFERENCE_DEBS="$d" RF_INFERENCE_CAMERA_DEBS="$d" ./build.sh test
```

模型加载、NPU 推理、精度和延迟需要单独在目标硬件验证。
