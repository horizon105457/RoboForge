# CM5 Base board checks

Use an identified, verified delivery on disposable media. Keep recovery
media available and isolate the development network. Review [credentials](identity.md)
and [network defaults](network-access.md) before first boot.

- Record the product, delivery checksum, board variant, boot medium and kernel.
  Check the active device tree, root PARTUUID, mounted BOOT partition and
  extlinux paths against the [disk layout](rockchip.md#sdmmc-layout).
- Test cold boot and reboot. Check failed units, filesystem expansion,
  clock synchronization, SSH host identity and recovery after a link loss.
- On full, check the desktop, hardware acceleration, [camera](camera.md)
  and [NPU](inference.md) with suitable peripherals. Check default service
  state before adding local models or starting a stream.
- Report inference accuracy, camera continuity and [timing](cm5-realtime.md)
  separately with workload, duration and observed failures.
- Test package upgrades and recovery on a separate copy. Review
  [kernel maintenance](rockchip.md#kernel-and-dtb-maintenance) first.

Keep device identifiers, credentials and raw network captures private.
