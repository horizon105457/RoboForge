# 受管模块契约

公共产品只有 minimal、full。站点模块通过本地配方或其 `extends` 片段声明。
配方决定需求，共享缓存保存资源，本次作业决定实际输入。

## 使用流程

以下命令均从 `./build.sh` 进入。只考虑已启用且符合配方限制的渠道。

| 命令 | 受管资源行为 |
|---|---|
| `prepare PRODUCT`、`build PRODUCT [RECIPE]` | 先查本地发行包，再查本地源码。两者都缺失时，先查上游发行，再查上游源码。只有 build 会接着构建 |
| `prepare PRODUCT --refresh [MODULE]` | 主动刷新指定模块，省略模块名则刷新整份配方。先查询上游发行，再按需查询源码 |
| `prepare PRODUCT --refresh [MODULE] --check` | 只查询上游元数据，不下载资产、不更新镜像。固定提交显示为声明值，准备时才验证 |
| `show`、`plan`、`parse`、`build PRODUCT [RECIPE] --offline` | 受管选源只查本地。缺少可用输入时停止，可先执行 prepare |
| `finish PRODUCT` | 沿用原镜像作业输入。作业记录不完整、配方改变或需要重建时拒绝继续 |

只有确认候选缺失才能尝试下一渠道。鉴权失败、查询异常、摘要或包身份不符都会终止操作。
资源按项保存，后续模块失败不回滚已准备好的其他资源。
刷新后的 `refreshed` 是上游候选，`selected` 是按普通本地规则选中的输入。
例如刷新了源码，但缓存中仍有匹配的发行包，下次构建仍选发行包。

本地选源无需 GitHub 登录。公开输入可匿名获取。包含私有模块的远端批次使用宿主机的 GitHub CLI 登录，见[取源说明](cloud-sources.md#first-build)。
Kas 在独立容器中加载基础配置。Tinfoil 提供 BitBake 的下载路径与校验设置，Fetcher 管理候选下载。
取源容器仅接收所需的模块信息，认证文件放在临时内存中，正式构建不接收这些文件。
正式配方从本地获取受管输入。`--offline` 只限制受管模块，构建镜像、Kas、APT 和其他第三方来源仍可能联网。

## 版本和渠道

公共注册表由 `config/default.yml` 引入。映射递归合并，列表整体替换。
共享产品固定发行版号与摘要或完整源码提交。自定义模块未指定版本和摘要时可跟踪稳定发行，未指定提交时可跟踪分支。
更换分支时如需跟踪新分支，清除继承的提交。要求唯一渠道时显式关闭另一渠道。

```yaml
# config/modules.yml
modules:
  sample-app:
    github: example/sample-app
    deb: {}
    source:
      branch: main
      build: debian
```

先合并配置，再确定启用状态和可用渠道。

| 层级 | 默认值与行为 |
|---|---|
| 普通模块 | `enabled` 缺省为 false。产品用 `enabled: true` 激活。仅有空映射不会激活模块 |
| 功能控制的模块 | 使能值只来自对应功能。注册表及产品均省略模块级 `enabled`，显式重复设置时报错。渠道设置仍可继承 |
| 已声明的 `deb` 或 `source` | 渠道内 `enabled` 缺省为 true。`deb: {}` 声明标准发行渠道。未声明的渠道不可用 |
| 已关闭的渠道 | `enabled: false` 保留其继承配置，允许子配方重新启用。它不参与候选解析或获取 |
| 已禁用的模块 | 仍检查配置结构和字段拼写，不要求远端访问、缓存或站点资产，不注册提供方、不请求安装 |
| 仅用作依赖 | `enabled: true` 与 `install: []` 一起使用。照常准备来源，是否构建取决于原生任务需求 |

```yaml
# 产品只启用模块，继承两个渠道
modules:
  sample-app: {enabled: true}
```

```yaml
# 开发产品强制使用源码，保留注册表中的源码构建参数
modules:
  sample-app:
    enabled: true
    deb: {enabled: false}
    source: {branch: develop}
```

```yaml
# 固定发行产品，禁止源码回退
modules:
  sample-app:
    enabled: true
    source: {enabled: false}
    deb: {version: "0.1.0"}
```

## 安装和提供方

按独立选版的工程注册。模块启用和顶层安装分开。install 缺省或 null 选择同名包，
空列表仅提供依赖。单包发行只支持同名包或空列表。
模块安装请求汇入 IMAGE_INSTALL，板型可追加包。packages 走 IMAGE_PREINSTALL，
native 选择原生配方，运行依赖由 APT 求解。配网模块只由网络、Wi-Fi 和配网功能共同启用。

专用配方以 RF_MODULE 声明归属，默认取 PN。同一工程的多个 Recipe 可在共用 include 中声明，
例如 camio。产品显式启用间接受管依赖。BitBake 负责提供方和任务图，未选中的源码提供方跳过。
source.build 支持 debian、[ros2](ros2-modules.md) 和 recipe。许可、平台约束、第三方输入与摘要由原配方负责。
模块开发副本不参与取源。详见[接入指南](modules.md)。

### 新模块的接入边界

标准 Debian 工程在组件仓维护 `debian/control`、`debian/rules`、测试和发行流程。
注册渠道后由产品声明安装包。普通模块使用 `source.build: debian`，不在宿主脚本中按模块名分支。
APT 负责二进制运行依赖。若构建依赖来自同一次 Isar 构建，还需由 BitBake 安排其提供方先就绪。
已有专用配方负责这些任务依赖、非根目录源码或外部补丁。新模块不应复制这些特例到通用框架。

共享产品为每个组件只启用一个渠道。普通应用使用同名 deb，并同时固定 `deb.version` 与 `deb.sha256`。
硬件组件固定 `source.commit`。本地配方可另行配置渠道。
`deb.depends` 和 `source.depends` 分别声明导入和源码构建需要的 BitBake 提供方。
`source.provides` 声明额外包名，普通发行版依赖由组件的 debian/control 维护。
摘要或身份校验失败会停止取源。

## 共享资源与作业边界

- Git 使用 Isar 的 `cache/downloads/git` 裸镜像。按完整提交或本地分支头选取，验证分支归属。
  既有镜像只允许目标分支快进。若刷新意外中断并留下 Git 锁，保留镜像并核实占用情况，不自动删除锁。
  受管源码暂不支持子模块和 Git LFS。
- 单包发行资产采用 `NAME_X.Y.Z_ARCH.deb`。准备阶段检查发行方 SHA-256 和包元数据，
  先发布包与 BitBake 完成标记，再把仓库、版本、架构、摘要写入相邻的 `.deb.json`。
  只选择有记录的上游包，按数字版本择高，同版优先 arm64、其次 all。
  同名资产身份冲突时停止。源码构建的 deb 不进入发行候选。缺少记录的散包不能直接选用。需要核实发行来源时，显式刷新该模块。
- 工作区互斥避免并发修改镜像。不同产品共享缓存，更新可改变其他跟踪产品下次选择。
  `prepare` 不冻结版本，`--refresh` 不自动清理更高的本地版本。需要回退时在配方中明确指定。
- 选源结果用于生成 Kas 输入。镜像作业沿用 `build/product.yml`，交付时原生元数据将
  选中的受管输入传入 `delivery.json` 的 modules 字段。该字段可能包含仅启用的依赖。
  实际安装包见 manifest。复现选型可将记录的来源和版本写回配方。完整镜像还受系统仓库、BSP 和工具链影响。
