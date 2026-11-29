#!/usr/bin/env python3
"""B3.4: list the absolute references of a TSB Neo overlay (PRG) into TSB Neo's code and data ($8000-$CFFF outside
the overlay itself), with TSB Neo's label names. Linear disassembly from the load address (data reads as code, so
the list can hold a few false entries). Usage: ovrefs.py <overlay.prg> [neo.lbl]"""
import os, re, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from neoinventory import OPS, MODES  # noqa: E402


def labels(p):
    d = collections.defaultdict(list)
    for ln in open(p):
        m = re.match(r"\s*([A-Za-z_][\w.]*)\s*=\s*\$([0-9a-fA-F]+)", ln)
        if m: d[int(m.group(2), 16)].append(m.group(1))
    return d


def refs(prg):
    base = prg[0] | prg[1] << 8; b = prg[2:]; end = base + len(b)
    out, pc = [], 0
    while pc < len(b):
        o = b[pc]
        if o not in OPS: pc += 1; continue
        mn, mode = OPS[o]; n = MODES[mode]
        if mode in ("abs", "abx", "aby", "ind") and pc + 2 < len(b):
            t = b[pc + 1] | b[pc + 2] << 8
            if 0x8000 <= t < 0xD000 and not base <= t < end: out.append((base + pc, mn, mode, t))
        pc += n
    return base, end, out


def main(a):
    prg = open(a[0], "rb").read()
    L = labels(a[1] if len(a) > 1 else os.path.join(os.path.dirname(__file__), "..", "build/b1/neo.lbl"))
    base, end, out = refs(prg)
    print("; %s: $%04X-$%04X, %d references into $8000-$CFFF" % (os.path.basename(a[0]), base, end - 1, len(out)))
    for at, mn, mode, t in out:
        print("%04x %s %-4s $%04x %s" % (at, mn, mode, t, ",".join(L.get(t, [])[:3])))


if __name__ == "__main__":
    main(sys.argv[1:])
