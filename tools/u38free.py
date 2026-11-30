#!/usr/bin/env python3
"""Free space of a TSB Ultra flash build (tools/u38gen.py flash DIR + ACME): bytes left in each flash bank's extras
(up to the common block) and in the always-visible RAM helpers (up to U38_C7_END). Usage: u38free.py DIR"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import u38gen  # noqa: E402


def free(d):
    lbl = {}
    for ln in open(os.path.join(d, "img.lbl")):
        m = re.match(r"\s*(\S+)\s*=\s*\$([0-9a-fA-F]+)", ln)
        if m: lbl[m.group(1)] = int(m.group(2), 16)
    banks = {}
    for m in re.finditer(r"; ---- bank (\d+) extras \(part (\w+)\)", open(os.path.join(d, "extras.a")).read()):
        banks[int(m.group(1))] = lbl["common_start"] - lbl[m.group(2) + "_x_end"]
    return banks, u38gen.U38_C7_END - lbl["c7_end"]


if __name__ == "__main__":
    b, c7 = free(sys.argv[1])
    print("flash banks (bytes free before the common block): " + ", ".join("%d: %d" % kv for kv in sorted(b.items())))
    print("always-visible RAM helpers: %d bytes free" % c7)
