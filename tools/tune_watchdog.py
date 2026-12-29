#!/usr/bin/env python3
"""v6: re-arm the ZX279133 0-CPU WOE TX engine after SER tx_reset.

Injects the re-arm block into target/linux/zte/patches-7.4/
428-net-zx279133-wifi-woe-offload.patch, right after the
"WOE%u SER tx_reset: ..." dev_info_ratelimited() call, and recomputes the
enclosing hunk header so the patch stays valid regardless of upstream drift.

Keeps OpenONU's own stall watchdog active (no watchdog disabling).
"""
import os
import re
import sys

PATCH = os.path.join("target", "linux", "zte", "patches-7.4",
                     "428-net-zx279133-wifi-woe-offload.patch")
MARK = "V6 SER re-arm"

BLOCK = [
    "\t\t/* " + MARK + ": SER leaves the 0-CPU TX engine halted",
    "\t\t * (cpu_dmad_rd frozen, txd_rd frozen, bp/tok rings full of",
    "\t\t * credits). Re-enable ENABLE|TX_EN before returning.",
    "\t\t */",
    "\t\t{",
    "\t\t\tu32 cval = readl(w->base + ZX133_WOE_CTRL);",
    "\t\t\tu32 want = cval | ZTE_WOE_CTRL_ENABLE | ZTE_WOE_CTRL_TX_EN;",
    "",
    "\t\t\tif (want != cval)",
    "\t\t\t\twritel(want, w->base + ZX133_WOE_CTRL);",
    "\t\t\t(void)readl(w->base + ZX133_WOE_CTRL);",
    "\t\t\tdev_info_ratelimited(w->dev,",
    "\t\t\t\t\t     \"WOE%u SER re-arm ctrl %#010x->%#010x cpu_dmad=%u/%u txd_rd=%u tok_rd=%u\\n\",",
    "\t\t\t\t\t     woe_id, cval,",
    "\t\t\t\t\t     readl(w->base + ZX133_WOE_CTRL),",
    "\t\t\t\t\t     readl(w->base +",
    "\t\t\t\t\t\t    ZX133_WOE_TX_CPU_DMAD_RD_UPD(band)),",
    "\t\t\t\t\t     readl(w->base +",
    "\t\t\t\t\t\t    ZX133_WOE_TX_CPU_DMAD_WR(band)),",
    "\t\t\t\t\t     readl(w->base +",
    "\t\t\t\t\t\t    ZX133_WOE_TX_TXD_RING_RD(ring)),",
    "\t\t\t\t\t     readl(w->base +",
    "\t\t\t\t\t\t    ZX133_WOE_TX_TOK_RING_RD(band)));",
    "\t\t}",
]


def main():
    if not os.path.exists(PATCH):
        print("v6: %s not found" % PATCH)
        return 1
    lines = open(PATCH, encoding="utf-8", errors="surrogateescape").read().split("\n")
    if any(MARK in l for l in lines):
        print("v6: already patched, skip")
        return 0

    # anchor: the SER tx_reset dev_info_ratelimited call, then its closing "post_tok_wr);"
    ai = None
    for i, l in enumerate(lines):
        if "SER tx_reset: bp_rd" in l:
            ai = i
            break
    if ai is None:
        print("v6: anchor 'SER tx_reset: bp_rd' not found")
        return 1

    ins = None
    for j in range(ai, min(ai + 12, len(lines))):
        if "post_tok_wr);" in lines[j]:
            ins = j + 1
            break
    if ins is None:
        print("v6: closing 'post_tok_wr);' not found after anchor")
        return 1

    # enclosing hunk
    hs = None
    for k in range(ins - 1, -1, -1):
        if lines[k].startswith("@@ "):
            hs = k
            break
    if hs is None:
        print("v6: enclosing hunk header not found")
        return 1
    m = re.match(r"@@ -(\d+),(\d+) \+(\d+),(\d+) @@", lines[hs])
    if not m:
        print("v6: unparsable hunk header: %r" % lines[hs])
        return 1

    new_lines = lines[:ins] + ["+" + b for b in BLOCK] + lines[ins:]

    # recompute the enclosing hunk counts
    he = len(new_lines)
    for k in range(hs + 1, len(new_lines)):
        if new_lines[k].startswith("@@ ") or new_lines[k].startswith("--- "):
            he = k
            break
    old_c = new_c = 0
    for l in new_lines[hs + 1:he]:
        if l.startswith("+"):
            new_c += 1
        elif l.startswith("-"):
            old_c += 1
        elif l.startswith(" ") or l == "":
            old_c += 1
            new_c += 1
    new_lines[hs] = "@@ -%s,%d +%s,%d @@" % (m.group(1), old_c, m.group(3), new_c)

    open(PATCH, "w", encoding="utf-8", errors="surrogateescape").write("\n".join(new_lines))
    print("v6: injected %d lines at patch line %d, hunk now -%d,%d +%d,%d"
          % (len(BLOCK), ins + 1, int(m.group(1)), old_c, int(m.group(3)), new_c))
    return 0


if __name__ == "__main__":
    sys.exit(main())
