# SPDX-License-Identifier: GPL-3.0-or-later
# Only the CM5 provider declares this topology.
RF_BOOT_EXTRA = " nohz_full=6-7 irqaffinity=0-5 isolcpus=managed_irq,6-7"
IMAGE_INSTALL:append = " roboforge-cm5-realtime"
