# Contributing to RoboForge

Discuss changes to supported architectures, package interfaces or release
policy before adding product-specific behavior to a shared layer.

- Keep hardware descriptions, board configuration and board-specific
  U-Boot inputs in the board repository. The BSP layer selects the board
  revision, SoC providers, kernel policy and boot layout. The generic rootfs
  target must remain usable without a board.
- Keep source adapters small. Fix packaging and application behavior in the
  module's own repository.
- Add a focused test for interface changes. Run `./build.sh test` locally.
  For kas and BitBake changes, run `bash tests/native.sh` on a trusted Linux
  builder and include any warnings in your review notes.
- State what you actually verified. Separate configuration, dry run, package
  installation, image assembly and board measurements.
- Never submit caches, build trees, device credentials, private overlays or
  proprietary binaries. Redact logs before sharing them.

Use SPDX-License-Identifier GPL-3.0-or-later for original RoboForge files.
Preserve third-party notices and identify the origin of imported material.
Do not submit changes you lack permission to distribute.
