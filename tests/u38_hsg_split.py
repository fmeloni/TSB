#!/usr/bin/env python3
"""D-2.0b (decided 29 Nov): picture check of TSB.HSG's split screen (£IS,10,20 : £I1) on PAL and NTSC.

The program (tests/u38/hsg_split.bas) loads TSB.HSG from the TSB Neo disk with GRAPHICS, gives the text area blue
(colour 6) and the hi-res area red (colour 2, empty bitmap, background nibble of the colour matrix at $C000), and
switches graphics on for text rows 10-19. VICE's display buffer is read after many IRQs (1-3 apart, so the
sync loop's jitter shows); every line of the 320x200 window must be one colour, and red exactly on the expected lines:
PAL 79-158 (TSB Neo's PAL timing: the switch falls into the border before line 79), NTSC 80-159 (Ultra's delay one
loop step longer, D-2.0b: the switch falls into the border after line 79; TSB Neo switches at x=300-316 of line 79 and
x=318 of line 159). A switch inside a line shows as a line with two colours. Memory goldens cannot see this.

Usage: u38_hsg_split.py [--crt build/u38_spike.crt] [--video pal|ntsc] [--samples N] [--expect-fail]
  --expect-fail: TSB Neo on NTSC (D-2.0b: Neo unchanged); passes when the split is NOT clean.
Prints per sample the lines with both colours and the switch position (pixels into the line).
"""
import collections, os, struct, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import vicemon, demo_capture  # noqa: E402

TEXT, GFX = 6, 2
GFX_LINES = range(80, 160)    # set in main(): PAL 79-158, NTSC 80-159


def window(v):
    b = v.cmd(0x84, bytes([1, 0]))
    fl, dw, dh, ox, oy, iw, ih, bpp, ln = struct.unpack("<IHHHHHHBI", b[:21])
    pix = b[4 + fl + 4:4 + fl + 4 + ln]
    return [pix[(oy + y) * dw + ox:(oy + y) * dw + ox + 320] for y in range(200)]


def analyse(rows):
    """-> (bad lines [(y, colours, first x of the new colour)], set of graphics lines)"""
    bad, gfx = [], set()
    for y, r in enumerate(rows):
        cs = set(x & 15 for x in r)
        if cs == {GFX}: gfx.add(y)
        elif cs != {TEXT}:
            x = next((i for i in range(1, 320) if (r[i] & 15) != (r[i - 1] & 15)), None)
            bad.append((y, sorted(cs), x))
    return bad, gfx


def main(a):
    crt, samples, expect_fail = os.path.join(ROOT, "build/u38_spike.crt"), 200, False
    while a:
        x = a.pop(0)
        if x == "--crt": crt = a.pop(0)
        elif x == "--samples": samples = int(a.pop(0))
        elif x == "--expect-fail": expect_fail = True
        elif x in ("--video", "--kernal", "--dos"): os.environ["C64_" + x[2:].upper()] = a.pop(0)
    global GFX_LINES
    GFX_LINES = range(79, 159) if vicemon.machine()[0] == "pal" else range(80, 160)
    name = os.path.splitext(os.path.basename(crt))[0]
    demo_capture.CRT_NAME = name
    demo_capture.NEO_LOOK = "u38" in name.lower() or "ultra" in name.lower() and name != "TSBUltra"
    d64 = os.path.join(ROOT, "corpus/tsbneo_260228.d64")
    if not os.path.exists(crt) or not os.path.exists(d64):
        print(f"SKIP u38_hsg_split: {crt} or the TSB Neo disk missing"); return 0
    stats, edges, n = collections.Counter(), collections.Counter(), 0
    with vicemon.Vice(crt=crt, d64=d64, timeout=600) as v:
        demo_capture.inject_and_run(v, os.path.join(ROOT, "tests/u38/hsg_split.bas"))
        for _ in range(3000):               # GRAPHICS loads TSB.HSG, the program sets up the split: until line 60
            v.frames(10)
            if v.mem(0x39, 0x3A, "ram") == bytes([60, 0]): break
        else: print("FAIL u38_hsg_split: the program did not reach line 60"); return 1
        for pk in filter(None, os.environ.get("HSG_POKE", "").split(",")):   # experiments: addr=value
            ad_, val = pk.split("="); v.poke(int(ad_, 16), [int(x, 16) for x in val.split("/")], "ram")
        v.frames(20)
        for i in range(samples):
            v.frames(1 + i % 3)             # (1-3 IRQs between samples: different phases)
            bad, gfx = analyse(window(v))
            n += 1
            for y, cs, x in bad: stats[y] += 1; edges[(y, tuple(cs), x)] += 1
            if not bad and gfx != set(GFX_LINES): stats["graphics lines %d-%d" % (min(gfx or [0]), max(gfx or [0]))] += 1
    m = vicemon.machine_name()
    clean = not stats
    print(f"{name} {m}: {n} samples, lines with both colours: "
          f"{dict(stats) if stats else 'none'}; (line, colours, x of the switch): {dict(edges.most_common(6))}")
    ok = clean != expect_fail
    print(("PASS" if ok else "FAIL") + f" u38_hsg_split ({name}, {m}{', expected not clean: TSB Neo unchanged' if expect_fail else ''})")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
