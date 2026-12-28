#!/usr/bin/env python3
"""Narrow the mt7915 ZTE-WOE TX stall trip condition.

Original trip condition treats any (hw_didx != woe_dmad_wr) or
(cpu_dmad_rd != cpu_dmad_wr) as evidence of a stall.  In 0-CPU offload the
hardware done index legitimately lags / freezes while the ring is simply idle,
so once a few CPU-DMAD entries are in flight the detector fires spuriously
every 6 s and walks the device into FALLBACK_SW.

New condition only trips when the TX token ring is actually drained
(in-flight tokens near depth), which is what a real stall looks like.
Line count is preserved so the unified hunk header stays valid.
"""
import sys
import pathlib

OLD = ("+\t\tbool stalled_cond =\n"
       "+\t\t\t(snap.hw_didx != snap.woe_dmad_wr) ||\n"
       "+\t\t\t(snap.cpu_dmad_rd != snap.cpu_dmad_wr) ||\n"
       "+\t\t\t(snap.token_depth > 64U &&\n"
       "+\t\t\t snap.in_flight_tokens >= snap.token_depth - 64U);")

NEW = ("+\t\tbool stalled_cond =\n"
       "+\t\t\t(snap.token_depth > 64U &&\n"
       "+\t\t\t snap.in_flight_tokens >= snap.token_depth - 64U) ||\n"
       "+\t\t\t(snap.token_depth > 8U &&\n"
       "+\t\t\t snap.in_flight_tokens >= (snap.token_depth >> 1));")


def main():
    path = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else
                        "package/kernel/mt76/patches/200-zte-mt7915-woe-0cpu-offload.patch")
    src = path.read_text()
    hits = src.count(OLD)
    if hits != 1:
        sys.exit("watchdog pattern hits=%d (expected 1)" % hits)
    out = src.replace(OLD, NEW)
    assert out.count("\n") == src.count("\n"), "line count changed"
    path.write_text(out)
    print("watchdog trip condition narrowed (token-exhaustion only)")


main()
