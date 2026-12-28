#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Isar writes the compressed bootstrap to stdout. Only filter stderr, and
# propagate mmdebstrap failures even when the log filter succeeds.
set -o pipefail
{
    mmdebstrap "$@" 2>&1 >&3 3>&- | LC_ALL=C awk '
        /^W: Tried to start delayed item .+, but failed$/ && seen[$0]++ {
            repeats++
            next
        }
        { print; fflush() }
        END {
            if (repeats)
                printf "W: APT repeated %.0f delayed-item warnings above\n", repeats
        }
    ' >&2
} 3>&1
