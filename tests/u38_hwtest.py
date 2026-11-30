#!/usr/bin/env python3
"""B4.6: run the real-hardware test disk (tests/hw/ultra-hwtest.d64) on TSB Ultra in VICE as a user does (LOAD at the
start-up screen, RUN) and compare its screen with tests/golden/hwtest/<machine>.txt, the output a real C64 of the
same kind must show. --capture writes the golden (check the PASS lines by hand first).
Usage: u38_hwtest.py [--video pal|ntsc|oldntsc] [--kernal stock|jiffy] [--dos stock|jiffy] [--capture] [--crt ..]"""
import os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import vicemon, demo_capture  # noqa: E402


def main(a):
    crt, capture = os.path.join(ROOT, "build/u38_spike.crt"), False
    while a:
        x = a.pop(0)
        if x in ("--video", "--kernal", "--dos"): os.environ["C64_" + x[2:].upper()] = a.pop(0)
        elif x == "--capture": capture = True
        elif x == "--crt": crt = a.pop(0)
    d64 = os.path.join(ROOT, "tests/hw/ultra-hwtest.d64")
    if not os.path.exists(crt): print("SKIP u38_hwtest: %s missing" % crt); return 0
    m = vicemon.machine_name()
    with vicemon.Vice(crt=crt, d64=d64, timeout=600) as v:
        demo_capture.wait_stable(v, 60, 1200)
        v.type('load"ultra-hwtest",8\rrun\r')
        t = None
        for _ in range(400):
            v.frames(10)
            t = demo_capture.grab(v).text()
            if re.search(r"summary:", t): v.frames(20); t = demo_capture.grab(v).text(); break
    rows = [re.sub(r"^\s*\d+\|", "", l).rstrip() for l in t.split("\n")[1:]]
    out = "\n".join(r for r in rows).rstrip() + "\n"
    g = os.path.join(ROOT, "tests/golden/hwtest", m + ".txt")
    if capture:
        os.makedirs(os.path.dirname(g), exist_ok=True); open(g, "w").write(out); print(out); print("captured", g); return 0
    want = open(g).read() if os.path.exists(g) else None
    ok = want == out and "fail" not in "".join(rows[3:]).lower().split("summary")[0]
    if not ok: print(out)
    print(("PASS" if ok else "FAIL") + f" u38_hwtest ({m}){'' if want else ': no golden ' + g}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
