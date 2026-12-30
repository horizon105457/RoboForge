# Integration decisions

- Keep [ARM64 SoC support](platform-architecture.md) separate from carrier wiring.
  SoC metadata selects compatible implementations. Recipes own driver
  versions and ABI checks. Preemption does not select CPU isolation.

- Treat the [RGA ABI](full-convergence.md#rga-放行条件) as a versioned
  kernel interface. Qualify the kernel and plugin off board before building
  an image. Verify actual conversion, buffer handling and stability on each
  board before claiming acceleration.

- Use [Mesa on both Rockchip families](desktop.md#gpu). Products select
  `features.gpu.enabled`. The SoC sets `RF_GPU_DRIVER` for its DRM interface.
  RK3588S uses Panthor with CSF firmware. RK3576 uses Panfrost with the
  hardware Job Manager. Keep the desktop and display choices independent.

- Product recipes combine board selection and software overlays. Resolve
  `extends` in order, then apply local values. Maps merge recursively and
  lists replace previous lists. Apply an explicit `--board` last, before provider selection.
  A recipe name identifies deliveries only. See [H1–H10](full-hardware.md). Review the result with `./build.sh show PRODUCT`.
- Keep `minimal` and `full` on Orange Pi CM5 Base (RK3588S). MiniCore V2
  uses the same module and its [own BSP](cloud-sources.md#optional-bsp-layer).
  Keep `full-yr7635` only during bring-up. Converge on one `full` when RK3576 meets its requirements. Both full recipes inherit
  [common applications](../config/overlays/full-common.yml) and select RT.
  Keep [CPU isolation](cm5-realtime.md) and accelerated media in the CM5
  product until the corresponding YR7635 capabilities are qualified.
- Keep boot files on a separate ext4 BOOT partition. Use the matching kernel,
  DTB and Debian hooks for [updates](rockchip.md#kernel-and-dtb-maintenance).
- Boot robots without operator input. Use one non-interactive extlinux
  entry and skip the U-Boot interrupt window on unattended targets. Keep
  serial logs and let the board select the [boot media](rockchip.md#u-boot-autoboot-policy).
- Modules own their code, packaging, services and tests. The [registry](../config/modules.yml)
  selects source commits or checksummed releases. APT resolves runtime
  dependencies. Keep source trees under `src/` independent of the build.
- The launcher uses kas and Isar. Reuse download and build caches only
  from trusted sources. Build from declared inputs and keep generated
  [deliveries](directories.md), local models and [identity material](identity.md)
  out of the source tree.
- [RC.2 governance](rc2-governance.md) separates operator login credentials
  from SSH server identity. A registered host key survives a reflash. An
  unregistered host gets its own identity on first boot so one disk can
  provision multiple devices. Password login stays enabled by default.
  Keep mutable client trust outside a first-boot delivery.
