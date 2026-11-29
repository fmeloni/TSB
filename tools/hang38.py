#!/usr/bin/env python3
"""Debug aid: run a program on a CRT for a few seconds, then sample 400 single steps: PC histogram with the flash
bank and labels. Usage: hang38.py <crt> <img.lbl> <prog.bas> [seconds]"""
import collections, os, re, struct, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vicemon, demo_capture  # noqa: E402
crt, lbl, bas = sys.argv[1:4]
L = {}
for ln in open(lbl):
    m = re.match(r"\s*([A-Za-z_][\w.]*)\s*=\s*\$([0-9a-fA-F]+)", ln)
    if m: L.setdefault(int(m.group(2), 16), []).append(m.group(1))
with vicemon.Vice(crt=crt, timeout=300) as v:
    demo_capture.inject_and_run(v, bas)
    v.resume(); time.sleep(float(sys.argv[4]) if len(sys.argv) > 4 else 4)
    c = collections.Counter()
    for i in range(400):
        r = v.registers(); c[(r[3], v.mem(0xDF0B, 0xDF0B, "cpu")[0], v.mem(1, 1, "cpu")[0])] += 1
        v.cmd(0x71, struct.pack("<BH", 0, 1)); v.wait_stopped()
    print("SP", hex(r[4]))
    for (pc, b, p), n in sorted(c.items()): print("%04x bank %d port %02x %4d %s" % (pc, b, p, n, ",".join(L.get(pc, [])[:4])))
