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

## Validation levels

- L0 runs `./build.sh test` on pushes and pull requests. Report all skips.
- L1 uses the manual Community plan workflow on the trusted default branch.
  Run `./build.sh prepare minimal`, `./build.sh fixture prepare robot-runtime`
  and `bash tests/native.sh community` locally. These jobs use public module
  inputs, without site data or vendor SDKs. For full, run `./build.sh prepare full`
  and `bash tests/native.sh full` on a separately authorized builder.
  The default `all` suite also exercises the source and board fixtures.
- L2 uses trusted package inputs. For example, set `RF_NETWORK_DEB` to the
  tested deb with its receipt and run `./build.sh test --require test_network_access`.
  A missing test, skipped case or failure makes this command fail. Select a
  specific unittest class or method when optional integrations are out of scope.
  Record the tested package version and digest. Never run untrusted inputs.
- L3 disk builds and L4 board tests require separate approval. See the
  [release checklist](docs/roadmap.md) for outstanding evidence.
