#!/usr/bin/env python3
"""Make dynamic CPU frequency scaling active on ZX279133 (F7615TV3).

Two facts found on the shipped image:
  1. target/linux/zte/zx279133/config-7.4 sets
     CONFIG_CPU_FREQ_DEFAULT_GOV_USERSPACE=y, so cpufreq-dt comes up in the
     `userspace` governor with no writer and stays at the boot rate (1 GHz).
  2. base-files/etc/init.d/zx279132-cpufreq promotes `userspace` -> `schedutil`
     only after `is_zx279132_soc` passes, i.e. only on `zte,zx279132`. On
     ZX279133 the promotion is skipped, so the CPU never scales.

Fix: default governor = schedutil, and drop the ZX279132-only gate so the
promotion (and the shared conntrack tuning) also runs on ZX279133.  The 4-core
IRQ-affinity block keeps its own ncpu >= 4 check, so dual-core stays untouched.
"""
import pathlib
import sys

CFG = pathlib.Path("target/linux/zte/zx279133/config-7.4")
INIT = pathlib.Path("target/linux/zte/zx279133/base-files/etc/init.d/zx279132-cpufreq")

USERSPACE_OLD = "CONFIG_CPU_FREQ_DEFAULT_GOV_USERSPACE=y"
USERSPACE_NEW = "# CONFIG_CPU_FREQ_DEFAULT_GOV_USERSPACE is not set"
SCHEDUTIL = "CONFIG_CPU_FREQ_DEFAULT_GOV_SCHEDUTIL=y"

GATE = "\tis_zx279132_soc || return 0\n"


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
    s = s.replace(GATE, "", 1)
    INIT.write_text(s)
    print("zx279132-cpufreq: ZX279132-only gate removed (ZX279133 now scales too)")


def main():
    fix_config()
    fix_init()


main()
