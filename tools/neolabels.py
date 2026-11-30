#!/usr/bin/env python3
"""TSB Neo's addresses for the Ultra Neo-only check (B4.4, decision 3 of 29 Nov): one source for the Python model
(tools/neodetect.py --target ultra) and the 6502 detector (tools/u38gen.py writes them as bitmaps into flash).

  NEO8      every TSB Neo label in $8000-$9FFF (build/tsbneo_disk.lbl, code and data) plus the corpus patch points
            there (reports/1.3-demo-baseline.md): rule 1 (a literal anywhere) and the LOAD start-address rule
  CODE8     the labels in $8000-$9FFF that start an instruction: rule 2 (JSR/JMP in a loaded file)
  PATCH_AB  the corpus patch points in $A000-$BFFF (PEEK/POKE/WAIT/SYS argument, LOAD start address); labels there
            do not count (SYS $A010 = mvit0 is Ultra memory)
  CODE_C    TSB Neo's code inside $C000-$CFFF (SYS there flags; POKE only into $C750-$C9CE), as the B1 rules

Usage: neolabels.py   print the counts
"""
import functools, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

PATCH8 = [0x8082, 0x80DC, 0x862E, 0x87A0, 0x897C, 0x897E, 0x8A3F, 0x8B11, 0x8B12, 0x8B18, 0x8B65, 0x947D, 0x9519,
          0x952B, 0x99CE, 0x99CF, 0x99D0, 0x9F22]
PATCH_AB = [0xA00E, 0xA09E, 0xA3EC, 0xA5D7, 0xA5DB, 0xB34B, 0xB903, 0xB912, 0xBB4A]
SYS_C = [(0xC750, 0xC9CE), (0xCC00, 0xCFFF)]      # SYS into Neo's code in $C000-$CFFF
POKE_C = [(0xC750, 0xC9CE)]                       # POKE / D!POKE into it (code patches)


@functools.lru_cache(None)
def sets():
    import u38gen
    g = u38gen.Gen()
    labs = {a for n, a in g.labels.items() if 0x8000 <= a < 0xA000}
    code = {i["addr"] for i in g.ins}
    return frozenset(labs | set(PATCH8)), frozenset(labs & code), frozenset(PATCH_AB)


def bitmap(addrs, lo=0x8000, hi=0xA000):
    """One bit per address lo..hi-1: byte (a-lo)>>3, bit 7-((a-lo)&7) (MSB first: lda tab,x / and mask)."""
    b = bytearray((hi - lo) // 8)
    for a in addrs:
        if lo <= a < hi: b[(a - lo) >> 3] |= 0x80 >> ((a - lo) & 7)
    return bytes(b)


if __name__ == "__main__":
    n8, c8, ab = sets()
    print(f"NEO8 {len(n8)} addresses, CODE8 {len(c8)}, PATCH_AB {len(ab)}")
