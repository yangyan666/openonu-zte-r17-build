#!/usr/bin/env python3
"""Field-test tuning of the mt7915 ZTE-WOE TX stall detector (WDVR5).

Two changes, both line-count preserving so the unified hunk headers stay
valid:

1.  Narrow the trip condition to token exhaustion.  The original condition
    treats any (hw_didx != woe_dmad_wr) or (cpu_dmad_rd != cpu_dmad_wr) as a
    stall, which is normal for an idle 0-CPU offload ring -> false alarms.

2.  Disable the trip action entirely (monitor only).  On the field unit every
    false alarm issues an MCU L1 SER that resets BOTH bands' TX rings while the
    NPU still holds DMA pointers into them, which ends in a hard hang and a
    board reset by the ZX279133 hardware watchdog (30 s).  With the TX credit
    leak already fixed by the v3 TKPLA reclaim patch there is no real stall to
    recover from, so the detector must not act.

Run from the OpenONU source root (or pass the patch path as argv[1]).
"""
import sys
import pathlib

COND_OLD = ("+\t\tbool stalled_cond =\n"
            "+\t\t\t(snap.hw_didx != snap.woe_dmad_wr) ||\n"
            "+\t\t\t(snap.cpu_dmad_rd != snap.cpu_dmad_wr) ||\n"
            "+\t\t\t(snap.token_depth > 64U &&\n"
            "+\t\t\t snap.in_flight_tokens >= snap.token_depth - 64U);")

COND_NEW = ("+\t\tbool stalled_cond =\n"
            "+\t\t\t(snap.token_depth > 64U &&\n"
            "+\t\t\t snap.in_flight_tokens >= snap.token_depth - 64U) ||\n"
            "+\t\t\t(snap.token_depth > 8U &&\n"
            "+\t\t\t snap.in_flight_tokens >= (snap.token_depth >> 1));")

TRIP_OLD = "+\t\t\tif (++b->stall_ticks >= MT7915_ZTE_WOE_STALL_LIMIT) {"
TRIP_NEW = ("+\t\t\tif (0 && ++b->stall_ticks >= MT7915_ZTE_WOE_STALL_LIMIT)"
            " { /* WDVR5: trip disabled, monitor only */")


def main():
    path = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else
                        "package/kernel/mt76/patches/200-zte-mt7915-woe-0cpu-offload.patch")
    src = path.read_text()
    lines_before = src.count("\n")

    for name, old, new in (("stalled_cond", COND_OLD, COND_NEW),
                           ("stall trip", TRIP_OLD, TRIP_NEW)):
        hits = src.count(old)
        if hits != 1:
            sys.exit("%s pattern hits=%d (expected 1)" % (name, hits))
        src = src.replace(old, new)

    if src.count("\n") != lines_before:
        sys.exit("line count changed, hunk headers would break")
    path.write_text(src)
    print("watchdog: trip condition narrowed + trip action disabled (monitor only)")


main()
