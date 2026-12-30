# Integration decisions

- Keep [ARM64 SoC support](platform-architecture.md) separate from carrier wiring.
  SoC metadata selects compatible implementations. Recipes own driver
  versions and ABI checks. Preemption does not select CPU isolation.

- Product recipes combine board selection and software overlays. Resolve
  `extends` in order, then apply local values. Maps merge recursively and
  lists replace previous lists. Review the result with `./build.sh show PRODUCT`.
- Both shared products select CM5 Base. The [optional carrier](cloud-sources.md#optional-bsp-layer)
  requires its own BSP. Keep hardware features in the board and chip layers.
  The full profile selects the RT kernel and [CPU isolation](cm5-realtime.md).
- Keep boot files on a separate ext4 BOOT partition. Use the matching kernel,
  DTB and Debian hooks for [updates](rockchip.md#kernel-and-dtb-maintenance).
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
