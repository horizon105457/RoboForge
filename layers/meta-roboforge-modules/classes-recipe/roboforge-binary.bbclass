# SPDX-License-Identifier: GPL-3.0-or-later
PN := "${BBEXTENDVARIANT}"
inherit roboforge-release

PR:pn-nm-network-access = "r1"
DESCRIPTION:pn-dronecan-tool = "Headless SocketCAN diagnostics and DroneCAN node maintenance"
DESCRIPTION:pn-telemetry-agent = "System telemetry agent with a local metrics endpoint"
DESCRIPTION:pn-proxy-manager = "Opt-in Bash, APT and Docker proxy settings"
DESCRIPTION:pn-nm-network-access = "NetworkManager site synchronization and maintenance AP"
