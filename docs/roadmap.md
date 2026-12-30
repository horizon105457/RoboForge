# Release checks

Follow [F1–F10](full-convergence.md) for the remaining Full integration work.
See [H1–H10](full-hardware.md) for product selection and hardware qualification across CM5 Base, MiniCore V2 and YR7635.

Before merging Full, validate published component revisions and package
the selected CSI backend. Check the RGA interface and package dependencies
offline. Keep the YR7635 DTB checks for the RK806 supplies, GPU, NPU,
RGA2, codecs and IOMMUs. Check the assembled HDMI path on MAIN V20.
Select a camera module and lens before enabling one CSI input and matching IQ.
Qualify rendering, inference, conversion and codecs on each carrier, including MiniCore V2.
Follow [S1–S5](full-convergence.md#构建空间治理) before allocating image space.

Track [RK3576 package and board qualification](platform-architecture.md) separately.
Review firmware terms before bootloader builds. Add board targets only after
the module, boot media, power and carrier wiring are identified.

Both [local full builds](platform-architecture.md#full) now have successful
launcher exit records. Repeat with clean caches and fixed source revisions
for release qualification. Track board checks and distribution separately.

Record the exact integration commit, component revisions, builder digest
and skipped tests with each result. Keep credentials and site files out of logs.

1. Review the source tree, licenses, embedded third-party code and notices.
   Resolve [vendor restrictions](distribution-boundary.md) for each intended use.
2. Check anonymous access from a clean clone without site files or shared caches.
   Run `./build.sh test`, then `prepare`, `show` and `plan` for each product
   through [the launcher](../README.md). Compare selected revisions and release
   checksums against the [registry](../config/modules.yml).
3. Build the changed ARM64 packages from the selected sources. Inspect copyright,
   installed files, dependencies and service defaults. Repeat applicable tests
   with trusted package fixtures and record remaining skips.
4. Build minimal and full separately in clean workspaces. Check each delivery
   with the launcher, compare manifests and verify the boot files, disk layout,
   expected packages and absence of site inputs or model weights.
5. Track [board acceptance](cm5-acceptance.md) separately. Review redistribution
   rights for each artifact before offering any binary download.

Follow the [RC.2 batch plan and acceptance criteria](rc2-governance.md).
Track deferred image and board checks separately from host results.
