# Working in RoboForge

Start here, then read [current status](docs/status.md) and the relevant
[design decisions](docs/decisions.md). Use [the roadmap](docs/roadmap.md)
for sequencing and [the build guide](README.md) for prerequisites.
This checkout is the active integration project. No predecessor workspace,
conversation history, site files or hardware manuals are required to start.

## Before editing

- Check the repository root, branch, worktree and index. Preserve unrelated
  edits, including untracked files. Check independent module repositories
  separately. Do not treat the contents of src/ as build inputs by default.
- Trace the selected product through config/recipes, config/overlays,
  config/boards and config/products into the provider layer. Inspect the
  resolved result with ./build.sh show PRODUCT. Do not edit generated
  build/ files. Prefer native kas, Isar, BitBake, Debian and systemd behavior.
- Keep implementation, packaging and component tests with the module.
  Integration selects versions and packages. Use ASCII in code, scripts,
  paths and configuration. Preserve third-party notices and upstream files.

## Execution and evidence

Use the root ./build.sh entry point. Run one native invocation at a time.
Do not change inputs during a running build. Use the pinned builder and
existing rootless profile. Do not run Docker, kas or BitBake by hand,
change host permissions, install host packages or mount devices.

1. Run ./build.sh test and report skipped fixtures. This needs no Docker.
2. For product or layer changes, run ./build.sh show PRODUCT and
   ./build.sh plan PRODUCT. Use ./build.sh parse PRODUCT for diagnostics.
   A plan does not fetch every input or build packages.
3. Scope package builds to the selected recipe. Obtain explicit approval
   for each whole image build, flash or deployment. Verify only identified,
   trusted artifacts. Extended image checks can execute target code.
4. Report host, package, image, board and timing evidence separately.
   Never use old images, their extracts or delivery archives as inputs.
   A build is not permission to connect to or modify a device.

## Local and release boundaries

- See [source access](docs/cloud-sources.md) and [distribution boundaries](docs/distribution-boundary.md).
  Never read or print private keys, password material or real network profiles.
  Do not copy site inputs into tests, logs, recipes or published artifacts.
- Local manuals, if present, have an index in private/reference/README.md.
  They are optional and excluded from Git. Do not link builds to them.
- Protect nested Git, private data and unique artifacts. Confirm the scope of
  cleanup. Use trash-put for existing files on this workspace. Stop on a
  refusal and resolve it with the owner. Do not bypass it.
- Stage only reviewed paths with explicit batch approval for Git changes.
  Obtain specific permission for commits, pushes and remote changes. Do not
  publish or change visibility. Do not accept licenses on anyone's behalf.

## Handoff

Keep status brief and replace superseded statements. Record durable choices
and their rationale in decisions, detailed evidence in the owning topic,
and future work in the roadmap. Update links when moving an entry point.
Never promote historical measurements or prior approvals into current facts.
