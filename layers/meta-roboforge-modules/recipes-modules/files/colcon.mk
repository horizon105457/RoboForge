# SPDX-License-Identifier: GPL-3.0-or-later
include /usr/share/dpkg/architecture.mk
include /usr/share/dpkg/buildflags.mk
export CFLAGS CXXFLAGS CPPFLAGS LDFLAGS
app := $(shell dpkg-parsechangelog -S Source)
prefix := $(CURDIR)/image/opt/$(app)
ifneq ($(DEB_BUILD_GNU_TYPE),$(DEB_HOST_GNU_TYPE))
cross := -DCMAKE_SYSTEM_NAME=Linux -DCMAKE_SYSTEM_PROCESSOR=$(DEB_HOST_GNU_CPU) \
         -DCMAKE_C_COMPILER=$(DEB_HOST_GNU_TYPE)-gcc -DCMAKE_CXX_COMPILER=$(DEB_HOST_GNU_TYPE)-g++ \
         -DPython3_EXECUTABLE=/usr/bin/python3
endif

override_dh_auto_clean:
override_dh_auto_configure:
override_dh_auto_test:

override_dh_auto_build:
	. /opt/ros/jazzy/setup.sh && colcon build --merge-install --install-base "$(prefix)" \
	    --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF $(cross)
	if test -d deploy/rootfs; then cp -a deploy/rootfs/. image/; fi
