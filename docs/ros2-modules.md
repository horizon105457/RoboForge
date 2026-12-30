## ROS 2 Jazzy modules

For a headless controller, save this as `config/recipes/local-control.yml`
(create the recipes directory if needed). It inherits the public development
login and network defaults. For a dedicated device, run `./build.sh init-local minimal rover1`
instead, append `../overlays/robot-runtime.yml` to its existing extends list
and add the CM5 boot policy shown below.

```yaml
extends: [../products/minimal.yml, ../overlays/robot-runtime.yml]
uboot: {policy: unattended}
```

Run `./build.sh prepare local-control`, then `show` and `plan` through
the same launcher. The overlay selects localhost discovery, Cyclone DDS,
ros2_control, CPU isolation and can-utils. A physical CAN link needs compatible
hardware. Lists replace inherited lists. Include can-utils if overriding packages.
The [native fixture](../tests/fixtures/recipes/robot-runtime.yml) exercises
this combination without compiling an image. On CM5 the unattended policy
skips the U-Boot keypress window and scans only TF and eMMC. Serial logs
remain available. Select `debug` during bench recovery if you need to
interrupt autoboot. Keep board policy in the recipe so the runtime feature
overlay can be reused independently.

## Packaging an application

Enable ROS 2 Jazzy on a Noble ARM64 product. For a standard ament_cmake
workspace without a root debian/ directory, create a local recipe such as
`config/recipes/local-demo.yml`. Keep site modules out of the shared registry.
Follow the [access guide](cloud-sources.md#first-build). Keep notices in the project.

```yaml
extends: [../products/full.yml]
modules:
  sample-app:
    enabled: true
    github: OWNER/REPO
    source:
      build: ros2
      branch: main
      ros2:
        build_depends: [ros-jazzy-rclcpp]
        depends: [ros-jazzy-rclcpp]
```

List target development packages under build_depends, extra runtime
packages under depends and prerequisite Isar recipes under recipes.
For example a target static library built by Isar belongs in both recipes
and build_depends. colcon discovers packages in the checkout. The default
single deb installs its merged tree under /opt/<module>. Validate
local_setup.bash after loading Jazzy. This adapter targets CMake packages.
Check cross compatibility separately for generators and Python extensions.

Optional deploy/debian/ files override the default single-package control
and rules. Keep the same source and binary name, use debhelper 13, and
reserve dh_auto_build for the platform. The image/ staging tree already
contains the application and optional deploy/rootfs/ files. Project-owned
postinst, prerm and other standard debhelper files can use #DEBHELPER#.
They must work offline during image assembly without hardware or a running
systemd. Never embed site credentials or start actuators during installation.

For binary consumption, register the stable GitHub repository and select the
deb as described in modules.md. For an application without a dedicated
provider select only the following module entry instead of source:

    sample-app: {enabled: true, github: OWNER/REPO, deb: {}}

The generic release provider uses dpkg-prebuilt. A standard GitHub Actions
artifact is not a stable Release. Never substitute it for a release asset.

### Project-owned dependencies and notices

Keep private compatibility headers in the consuming package and scope their
include paths to the target. Declare external build dependencies in the site
recipe. The adapter does not inject project headers or collect license text
from the build environment. Supply deploy/debian/copyright with the project's
binary distribution notices, including embedded code and static libraries.
The adapter copies it unchanged for debhelper. Review the selected source
revision together with any change to these requirements.
