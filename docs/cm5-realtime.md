# CM5 实时策略

minimal 使用共享 CPU。full 默认选择 `kernel.preemption: rt` 和 `features.realtime.mode: isolated`。
前者决定内核抢占模型，后者让板级提供方安装隔离策略。只需要 RT 内核时，可在派生配方中选择共享 CPU。

```yaml
extends: [../products/full.yml]
features:
  realtime: {mode: shared}
```

共享模式不安装隔离包，也不追加隔离参数。两种模式复用同一份 RT 内核与 DTB。
没有运行时配方解析器、配置恢复服务或轮询守护进程。

## 在已安装的系统上调整

修改下表中的原生配置，然后重启。尽量在一次维护窗口内完成相互关联的修改。
有实时工作负载时，应先停止负载并保留可恢复的启动项与控制台入口。

| 位置 | 初值和作用 |
| --- | --- |
| `/etc/u-boot-menu/conf.d/90-product.conf` 的 `U_BOOT_PARAMETERS` | `nohz_full=6-7 irqaffinity=0-5 isolcpus=managed_irq,6-7`。保留控制台和其余参数。根分区由 `U_BOOT_ROOT` 指定 |
| `/etc/systemd/system.conf.d/60-roboforge.conf` | 管理器和普通进程继承 `CPUAffinity=0-5` |
| `/etc/systemd/system/{system,user,machine}.slice.d/60-roboforge.conf` | 三个普通域使用 `AllowedCPUs=0-5`，包括用户会话和通常的系统服务 |
| `/etc/systemd/system/roboforgert.slice` | 独立顶层 slice 可使用 CPU 6、7，按需启动 |
| `/etc/tmpfiles.d/60-roboforge-cpu.conf` | 启动时将非绑定工作队列掩码设为十六进制 `3f`。策略域 0 和 4 使用 schedutil，域 6 使用 performance，CPU 6、7 保留浅空闲，关闭 state1 |

上表中的六份 `/etc` 文件由 `roboforge-cm5-realtime` 作为 Debian conffiles 安装。
需要本地优先级时，systemd 也支持排序更靠后的 drop-in。覆盖累加型的 `CPUAffinity` 时应先用空赋值清除旧集合。
tmpfiles 的 `w!` 只在带 `--boot` 的执行中写入。这里使用现场内核暴露的拓扑与状态序号，换内核需要重新核实。
调整分核时一并调整工作队列位掩码、共享调频域和工作负载。修改 `/etc` 后不需要重新构建。
更新内核参数前确认 /boot 已挂载，修改后执行 `sudo u-boot-update`，核对生成的 `/boot/extlinux/extlinux.conf`。
内核安装钩子会重新生成该文件。重启后用 `cat /proc/cmdline` 核实实际参数。

## 让一个明确选定的服务使用实时核

给实际工作负载的系统级服务添加 drop-in，例如 `/etc/systemd/system/example.service.d/60-realtime.conf`。

```ini
[Service]
Slice=roboforgert.slice
CPUAffinity=6-7
```

显式设置两项可避免继承管理器的普通 CPU 亲和性。登录用户和默认容器不会自动移入实时域。
调度策略、实时优先级、锁页限额归具体服务，需按实际周期和阻塞路径验证。
本策略没有全局授予 FIFO 或取消内核 RT 节流，也没有给动态分配的中断编号写固定规则。

## 板端验收

在新镜像首次启动与调整后分别读取下列状态。最后一条需要目标服务已运行。

```sh
cat /proc/cmdline /sys/devices/system/cpu/nohz_full
cat /proc/irq/default_smp_affinity /sys/devices/virtual/workqueue/cpumask
systemctl show system.slice user.slice machine.slice -p AllowedCPUs -p EffectiveCPUs
cat /proc/interrupts
ps -eLo pid,cls,rtprio,psr,comm | grep 'irq/'
cat /sys/devices/system/cpu/cpufreq/policy*/scaling_governor
cat /sys/devices/system/cpu/cpu[67]/cpuidle/state*/{latency,disable}
systemctl show example.service -p Slice -p EffectiveCPUs -p MainPID
```

`managed_irq` 只针对可管理中断，不能仅凭 `/sys/devices/system/cpu/isolated` 判定调度域。
按设备名称找出本次启动的 IRQ，再查 `/proc/irq/<N>/effective_affinity_list`。
检查热插拔与驱动重载后是否漂移。调频、空闲延迟、功耗和负载下的尾延迟需要实测。

