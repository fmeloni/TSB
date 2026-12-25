#!/usr/bin/env python3
"""B4.6: build tests/hw/ultra-hwtest.d64 from tests/hw/ultra-hwtest.bas (TSB Ultra's tokenizer, tools/tsblist.crunch
with ultra=True) and tests/hw/raster.a (ACME, as DATA). The disk holds only this program (no ROM bytes).
Usage: build.py [--check]   --check: rebuild in a temp folder and compare the program with the committed disk."""
import os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import tsblist, vicemon  # noqa: E402
HW = os.path.join(ROOT, "tests/hw")


def program():
    tmp = tempfile.mkdtemp(prefix="hwtest_")
    subprocess.run([os.environ.get("ACME", "acme"), "-f", "plain", "-o", os.path.join(tmp, "r.bin"),
                    os.path.join(HW, "raster.a")], check=True)
    code = open(os.path.join(tmp, "r.bin"), "rb").read()
    assert len(code) == 26, len(code)
    lines = []
    for l in open(os.path.join(HW, "ultra-hwtest.bas")):
        l = l.rstrip("\n")
        if not l.strip() or l.startswith(";"): continue
        l = l.replace("@RASTER@", "data " + ",".join(str(b) for b in code))
        # capitals in the source are shifted letters ($C1-$DA), as on TSB Ultra's start-up screen (crunch folds case)
        lines.append("".join(chr(ord(c) + 128) if "A" <= c <= "Z" else c for c in l))
    return tsblist.make_prg(lines, ultra=True)


def disk(prg, path):
    tmp = tempfile.mkdtemp(prefix="hwtest_")
    p = os.path.join(tmp, "p.prg"); open(p, "wb").write(prg)
    c1541 = os.path.join(os.path.dirname(vicemon.find_vice()[0]), "c1541")
    if os.path.exists(path): os.remove(path)
    subprocess.run([c1541, "-format", "tsb ultra hwtest,b4", "d64", path, "-write", p, "ultra-hwtest"],
                   check=True, capture_output=True)


def main(a):
    prg = program()
    if "--check" in a:
        d = open(os.path.join(HW, "ultra-hwtest.d64"), "rb").read()
        for name, ty, blocks, t, s in tsblist.directory(d):
            if name.lower() == "ultra-hwtest":
                ok = tsblist.read_file(d, t, s) == prg
                print(("PASS" if ok else "FAIL") + " hwtest disk: the program on tests/hw/ultra-hwtest.d64 is the "
                      "build of ultra-hwtest.bas" + ("" if ok else " (run tests/hw/build.py)"))
                return 0 if ok else 1
        print("FAIL hwtest disk: no ULTRA-HWTEST on the disk"); return 1
    disk(prg, os.path.join(HW, "ultra-hwtest.d64"))
    print(f"tests/hw/ultra-hwtest.d64: ULTRA-HWTEST, {len(prg) - 2} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
