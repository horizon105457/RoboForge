# 源码与发行边界

仓库提供构建配方。构建前请核对[取源清单](cloud-sources.md)和上游条款，自行确认所需权限。能够下载或完成编译不代表可以分发二进制文件或磁盘镜像。

## 源码与软件包

- CamIO 主包、CSI 和 RGA 的自研部分采用 GPL-3.0-or-later。审核链接条件，分发时按许可提供对应源码与修改。UnixFD 修改版按 LGPL-2.1-or-later 打包，保留上游源码、补丁、COPYING 和版权声明。
- YOLO 和 LLM 自研部分采用 Apache-2.0。YOLO 链接 librknnrt 和 librga，并可动态加载 GPL 版 librkrobot-camera-api.so.3。审核组合交付时需覆盖可选接口。LLM 链接[独立上游的预编译库](https://github.com/airockchip/rknn-llm/tree/f7df8e5de9b40dc7aaa66194cf14d4895aaf159a/rkllm-runtime/Linux/librkllm_api)。检查应用包是否夹带厂商头、库、模型或转换工具。
- NPU 设备访问规则、安装脚本及诊断程序使用 GPL-3.0-or-later。DroneCAN 的 Python 依赖、libcanard 和 DSDL 分别保留上游许可。
- 核对内核、U-Boot、设备树、补丁和对应源码。分别审查 rkbin、无线固件、Mali 固件、媒体库及 Ubuntu、ROS 2 软件包的再分发条件。

## 加速库与公开构建

以[固定版本及许可原文](../layers/meta-roboforge-rockchip/NOTICE.md)为准。公开前应逐项确认源码、配方和补丁的授权。构建者从上游获取输入。不要将下载缓存、厂商开发包、运行包、整盘镜像或交付目录上传到公开 Release 或 CI 附件。

- **RGA**。CamIO 使用 Rockchip [librga 1.8.0 的用户空间声明](https://github.com/airockchip/librga/blob/3f9fd5176be9e1e8d9aec9e1202a0168ff205175/include/rga.h)。开发包保留原头及许可，插件包附带版权说明与 Apache-2.0 原文。自研部分采用 GPL-3.0-or-later，见 [Apache 兼容性说明](https://www.apache.org/licenses/GPL-compatibility.html)。YOLO 独立使用 librga 1.10.6，预编译库分发范围仍需确认。
- **RKNN 2.5.0**。获取前由使用者审阅并接受协议。第 1.1、2.2、2.3 节涉及用途、第三方软件和开源组件。不要据此推定可以公开分发原始 SDK、头文件、运行库或 Lite2。YOLO 动态链接运行库，发布可执行文件前还需核对链接授权。公开 CI 仅运行无 SDK 测试。
- **RKLLM 1.2.3**。源码再分发保留版权、条件和免责声明。二进制再分发在随附资料中保留这些内容，不使用权利人或贡献者名义背书。保留 ggml、llama.cpp 的 MIT 声明。模型和转换工具另行核对。

单独核对 RKNN Lite2 的许可和 librga 1.10.6 的 COPYING 对预编译库的适用范围，保留 DRM 头各自的声明。

四个辅助模块 dronecan-tool、nm-network-access、proxy-manager、telemetry-agent 沿用各自的 MIT 声明。可选 MiniCore BSP 的设备树按原文件和组合设备树的声明处理。各仓源码清单的文件名检查不能替代逐文件审核。

### RKAIQ 6.33.0

H8 在同一提交中核对了 [RK3576 专包](../layers/meta-roboforge-rockchip/recipes-multimedia/rkaiq/rkaiq-isp39.inc)。原包 SHA-256 为 `2d2b6342a26a091db0d540a4047152d22e2206043a7589855eca6e3d97112543`。643 个头文件中有 13 个匹配下述限制关键词。本次权限确认只覆盖本地核验、编译和单包测试。公共镜像、源码镜像站、二进制包、CI 缓存和 IQ 分发仍需独立核对。未使用厂家整盘里的 6.32.0 库。

对照 [rkaiq.inc](../layers/meta-roboforge-rockchip/recipes-multimedia/rkaiq/rkaiq.inc) 校验上游 deb。固定提交的包目录只有四款芯片的 deb，RK3588 包内未找到独立的许可或 copyright 文件。开发包 638 个头中，13 个明确要求复制、修改或分发前取得书面许可。

用 CamIO 的 Makefile 指定 `ISP_ABI=30`，将 `AIQ_INCLUDE_DIR` 指向解包后的 ISP30 头目录，用宿主 G++ 的 `-M -H` 统计依赖（含系统头，按路径去重）。356 个厂商头中有 11 个带上述限制。复核时搜索 `No part of this work` 和 `written permission`。典型引用链如下。

```text
aiq_rkaiq_impl.hpp
  rk_aiq_user_api2_sysctl.h
    rk_aiq.h
      rk_aiq_types.h
        rk_aiq_types_atmo_algo.h
```

入口头的 Apache-2.0 声明不覆盖整条链。上述计数说明编译会读取这些文件，不能据此认定二进制含有受限实现。运行包还会用 `chrpath -d` 移除厂商库的 DT_RPATH。向权利人分别确认开发者和 CI 复制、编译这些头的权限，CSI 插件的公开分发权限，以及修改、重打包和随镜像分发运行库的权限。仅有上游下载地址或 SOURCE.roboforge 记录不足以放行。暂缓涉及这些输入的公开 CI、CSI 包和依赖它的完整套件。独立 RGA 插件不经过此接口。

## 交付检查

逐项比对当前提交、第三方代码和许可原文。核对源包与二进制包对应关系、动态依赖及运行时加载项。CSI 后端运行时加载 librkaiq.so，仅检查 ELF 依赖表会漏掉它。公开 CI 避免获取受限输入。

开发镜像含[公开测试账户和身份材料](identity.md)。禁止公开上传凭据、真实网络配置、模型、下载缓存或未经审核的镜像。

## 社区构建与公开发行

[无桌面控制环境](ros2-modules.md)从 minimal 叠加 robot-runtime，避免选择 CSI、RKAIQ、RKNN、RKLLM 和桌面 GPU 固件。必要的启动固件仍按原条款审核。full 继续保留完整功能，仅在已确认权限的构建器验证。公开 CI 仅执行不需要受限输入的检查。

自建 Wic 仍含管理者登录授权。未来提供公共二进制前，需另行验证镜像不带任何维护者登录授权、预置主机密钥、固定 machine-id 和站点材料，说明公共登录策略，并逐项核对软件包及固件的分发许可。当前不提供此类下载。
