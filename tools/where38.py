#!/usr/bin/env python3
"""Debug aid: which source line of the Ultra flash build runs at a pseudo address in a bank.
Usage: where38.py <builddir> <bank> <$addr> [context lines]"""
import json, os, re, subprocess, sys
bd, bank, addr = sys.argv[1], int(sys.argv[2]), int(sys.argv[3].lstrip("$"), 16)
ctx = int(sys.argv[4]) if len(sys.argv) > 4 else 6
L = {}
for ln in open(os.path.join(bd, "img.lbl")):
    m = re.match(r"\s*([A-Za-z_][\w.]*)\s*=\s*\$([0-9a-fA-F]+)", ln)
    if m: L[m.group(1)] = int(m.group(2), 16)
parts = json.load(open(os.path.join(bd, "parts.json")))
if bank == 0:   # RAM: C7 area / common / DF
    real = addr
else:
    k = [p[0] for p in parts if p[3] == bank][0]
    if addr < L["part%s_end" % k]: real = L["part%s_real" % k] + addr - 0xA000
    elif addr < L["%s_x_end" % k]: real = L["%s_x_real" % k] + addr - L["%s_x_start" % k]
    else: real = 0x0400 + addr - L["common_start"]
rows = open(os.path.join(bd, "img.rep"), encoding="latin-1").read().split("\n")
hit = [i for i, r in enumerate(rows) if re.match(r"^\s*\d+\s+%04x\s" % real, r)]
print("real $%04x" % real)
for i in hit[:1]:
    print("\n".join(rows[max(0, i - ctx):i + 3]))
