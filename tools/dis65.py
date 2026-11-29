#!/usr/bin/env python3
"""Tiny linear 6502 disassembler for B3 overlay work. Usage: dis65.py <prg> <$from> <$to>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from neoinventory import OPS, MODES  # noqa: E402
FMT = {"imp": "", "acc": "", "imm": "#$%02x", "zp": "$%02x", "zpx": "$%02x,x", "zpy": "$%02x,y", "izx": "($%02x,x)",
       "izy": "($%02x),y", "rel": "rel", "abs": "$%04x", "abx": "$%04x,x", "aby": "$%04x,y", "ind": "($%04x)"}


def dis(prg, a, z):
    base = prg[0] | prg[1] << 8; b = prg[2:]; pc = a - base
    while pc < len(b) and base + pc < z:
        o = b[pc]
        if o not in OPS: print("%04x  %02x        !byte" % (base + pc, o)); pc += 1; continue
        mn, mode = OPS[o]; n = MODES[mode]; raw = b[pc:pc + n]
        if mode == "rel": arg = "$%04x" % ((base + pc + 2 + (raw[1] - 256 if raw[1] > 127 else raw[1])) & 0xffff)
        elif n == 3: arg = FMT[mode] % (raw[1] | raw[2] << 8)
        elif n == 2: arg = FMT[mode] % raw[1]
        else: arg = ""
        print("%04x  %-8s  %s %s" % (base + pc, raw.hex(" "), mn, arg)); pc += n


if __name__ == "__main__":
    dis(open(sys.argv[1], "rb").read(), int(sys.argv[2].lstrip("$"), 16), int(sys.argv[3].lstrip("$"), 16))
