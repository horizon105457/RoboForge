# Build status

This is a source candidate for Orange Pi CM5 Base. Start with the
[build guide](../README.md) and [input list](cloud-sources.md).

| Product | Expected contents |
| --- | --- |
| [minimal](../config/products/minimal.yml) | Ubuntu Noble ARM64, boot stack, network access and proxy tools |
| [full](../config/products/full.yml) | Desktop, ROS 2, development tools, hardware media, CamIO, telemetry and inference tools without weights |

Anonymous access to every pinned input and clean builds of both products
still need verification for this snapshot. Check the [distribution
boundaries](distribution-boundary.md) before fetching vendor inputs.
Keep [device credentials](identity.md) and generated deliveries private.

See [design decisions](decisions.md), [release checks](roadmap.md)
and [board checks](cm5-acceptance.md).
