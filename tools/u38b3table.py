#!/usr/bin/env python3
"""Phase B3: the D4 table for reports/B3-port.md from build/u38/bench3/ (tools/u38bench.py runs of tests/bench/*.bas on
TSB Neo, the Ultra flash CRT and a stock C64, PAL and NTSC; make bench-ultra). D4 (Fafa, 29 Nov): slowdown against
TSB Neo, median <= 10% and worst <= 15% over the 7 benchmarks. Usage: u38b3table.py [dir]"""
import json, os, statistics, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = ["tsb_flow", "tsb_hires", "tsb_screen", "tsb_text", "v2_goto", "v2_math", "v2_string"]


def load(d, s, v, b):
    f = os.path.join(d, f"{s}_{v}_{b}.json")
    return list(json.load(open(f)).values())[0] if os.path.exists(f) else None


def main(a):
    d = a[0] if a else os.path.join(ROOT, "build/u38/bench3")
    ok = True
    for v in ("pal", "ntsc"):
        print(f"\n**{v.upper()}** (cycles from RUN to READY., MEMSIZ $6000 on every system)\n")
        print("| benchmark | TSB Neo | TSB Ultra | Ultra vs Neo | Neo vs stock | Ultra vs stock | vars as Neo |")
        print("|---|---:|---:|---:|---:|---:|:-:|")
        sl = []
        for b in B:
            n, u, s = load(d, "neo", v, b), load(d, "ultra", v, b), load(d, "stock", v, b)
            r = (u["cycles"] / n["cycles"] - 1) * 100; sl.append(r)
            ns = "%+.1f%%" % ((n["cycles"] / s["cycles"] - 1) * 100) if s else "–"
            us = "%+.1f%%" % ((u["cycles"] / s["cycles"] - 1) * 100) if s else "–"
            same = n["vars"] == u["vars"]; ok &= same
            print(f"| {b} | {n['cycles']:,} | {u['cycles']:,} | {r:+.1f}% | {ns} | {us} | {'yes' if same else 'NO'} |")
        med, worst = statistics.median(sl), max(sl)
        ok &= med <= 10 and worst <= 15
        print(f"\nMedian {med:+.1f}% (target <= 10%), worst {worst:+.1f}% ({B[sl.index(worst)]}, target <= 15%): "
              f"{'met' if med <= 10 and worst <= 15 else 'NOT met'}.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
