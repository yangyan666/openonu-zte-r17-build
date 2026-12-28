#!/usr/bin/env python3
"""Enable ZWRT-style dynamic CPU scaling on ZX279133 (F7615TV3).

Findings on the shipped r22 image:
  1. target/linux/zte/zx279133/config-7.4 sets
     CONFIG_CPU_FREQ_DEFAULT_GOV_USERSPACE=y, so cpufreq-dt comes up in the
     `userspace` governor with nobody writing scaling_setspeed -> pinned at the
     boot rate (1 GHz).
  2. base-files/etc/init.d/zx279132-cpufreq promotes userspace -> schedutil
     only after `is_zx279132_soc`, i.e. only on zte,zx279132. ZX279133 skips it.
  3. Even with schedutil, nothing clamps the top rate, so the table
     500/688/900/1000/1100/1200/1300/1400 MHz is free to run to 1.4 GHz.

Fix (ZWRT-equivalent):
  * default governor -> schedutil in the target kernel config
  * drop the ZX279132-only gate so the promotion also runs on ZX279133
  * add /etc/init.d/cpufreq-zx279133 (START=19) clamping 500 MHz .. 1000 MHz,
    the same dynamic window ZWRT uses on this SoC
"""
import os
import pathlib
import sys

CFG = pathlib.Path("target/linux/zte/zx279133/config-7.4")
INIT = pathlib.Path("target/linux/zte/zx279133/base-files/etc/init.d/zx279132-cpufreq")
LIMITS = pathlib.Path("target/linux/zte/zx279133/base-files/etc/init.d/cpufreq-zx279133")

USERSPACE_OLD = "CONFIG_CPU_FREQ_DEFAULT_GOV_USERSPACE=y"
USERSPACE_NEW = "# CONFIG_CPU_FREQ_DEFAULT_GOV_USERSPACE is not set"
SCHEDUTIL = "CONFIG_CPU_FREQ_DEFAULT_GOV_SCHEDUTIL=y"
GATE = "\tis_zx279132_soc || return 0\n"

LIMITS_BODY = """#!/bin/sh /etc/rc.common
# ZX279133 (F7615TV3): ZWRT-style dynamic scaling, 500 MHz .. 1000 MHz.
START=19

apply_limits() {
\tfor p in /sys/devices/system/cpu/cpufreq/policy*; do
\t\t[ -d "$p" ] || continue
\t\tprintf '500000' > "$p/scaling_min_freq" 2>/dev/null
\t\tprintf '1000000' > "$p/scaling_max_freq" 2>/dev/null
\t\tif grep -q schedutil "$p/scaling_available_governors" 2>/dev/null; then
\t\t\tprintf 'schedutil' > "$p/scaling_governor" 2>/dev/null
\t\tfi
\tdone
}

start() {
\tapply_limits
}

boot() {
\tapply_limits
}
"""


def fix_config():
    s = CFG.read_text()
    if USERSPACE_OLD not in s:
        sys.exit("config: userspace default governor line not found")
    s = s.replace(USERSPACE_OLD, USERSPACE_NEW + "\n" + SCHEDUTIL, 1)
    CFG.write_text(s)
    print("config-7.4: default governor -> schedutil")


def fix_init():
    s = INIT.read_text()
    n = s.count(GATE)
    if n != 1:
        sys.exit("init script: gate hits=%d (expected 1)" % n)
    INIT.write_text(s.replace(GATE, "", 1))
    print("zx279132-cpufreq: ZX279132-only gate removed")


def add_limits():
    LIMITS.write_text(LIMITS_BODY)
    os.chmod(LIMITS, 0o755)
    print("cpufreq-zx279133: 500-1000 MHz window installed")


def main():
    fix_config()
    fix_init()
    add_limits()


main()