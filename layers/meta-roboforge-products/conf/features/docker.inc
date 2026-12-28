# SPDX-License-Identifier: GPL-3.0-or-later
DISTRO_APT_SOURCES:arm64 = "conf/distro/noble-universe-arm64.list"
IMAGE_PREINSTALL:append = " docker.io${@' docker-compose-v2' if d.getVar('RF_FEATURE_DOCKER_COMPOSE') == '1' else ''}"
RF_ACCESS_GROUPS:append = "${@' docker' if d.getVar('RF_FEATURE_DOCKER_USER_ACCESS') == '1' else ''}"
