#!/usr/bin/env python3
"""Phase B4 tests of TSB Ultra (build/u38_spike.crt) in VICE (decisions 3 and B4.3 of 29 Nov; 30 Nov: the Neo-only
check is pending, built only with U38_NEOCHECK=1 -- detect, switch and load need that build):

  detect   every program of tests/detector/cases_ultra.json typed in and RUN: the Neo-only warning appears exactly
           for the cases the Python model flags (tools/neodetect.scan_ultra), so the 6502 detector and the model agree
  protect  tests/u38/b4prot.bas with tests/u38/b4mc.a on a scratch disk: LOAD"B4MC",8,1 to $A000 + SYS 40960 /
           SYS 40976 run it, MEMPEEK inside LOAD's reservation, MEM RESERVE 2048 + POKE/MEMPEEK/D!POKE at 41019,
           ?ILLEGAL ULTRA ACCESS ERROR (ERRN 46) for POKE, SYS, MEMPEEK, D!POKE beyond the reservation (D!POKE 40959:
           its second byte), POKE 56 + $8000 RAM without a warning, PEEK reads the BASIC ROM; also the message itself
  reserve  direct mode: LOAD"B4MC",8,1 (to $A000) then SYS 40960 runs it without an error (LOAD's reservation from
           the end address), and POKE beyond the loaded part still errors. Fafa, 30 Nov: NEW keeps the reservation
           (LOAD / NEW / SYS 40960 runs; MEM RESERVE 2048 / NEW / POKE 41019,1 no error), LOAD only grows it (B4BIG to
           $A0FF then B4MC: $A0FF still reserved, $A100 not), a reset ends it (POKE 41019,1 errors)
  nocheck  (default build) a Neo-only program RUNs in Ultra without a warning; LOAD"EXT.DIRSELECT",8,1 loads without one
  switch   a Neo-only program: Y -> TSB Neo boots with the program and RUNs it (its code $8000-$BFFF byte-identical to
           the released image afterwards); N -> it runs in Ultra; a Neo-only program over 30,719 bytes: the warning
           without Y, it runs in Ultra
  load     LOAD"EXT.DIRSELECT",8,1 in direct mode (a file calling TSB Neo's code, rule 2): the warning; Y -> TSB Neo
           with the BASIC program kept and not RUN
Usage: u38_b4.py [--video pal|ntsc] [--kernal ..] [--dos ..] [detect|protect|reserve|nocheck|switch|load ...] [-j N]
Default: protect, reserve, nocheck; with U38_NEOCHECK=1: protect, reserve, detect, switch, load.
"""
import concurrent.futures as cf, json, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import vicemon, demo_capture, tsblist, neodetect  # noqa: E402

CRT = os.environ.get("U38_CRT") or os.path.join(ROOT, "build/u38_spike.crt")   # U38_CRT: e.g. a U38_NEOCHECK=1 build
D64 = os.path.join(ROOT, "corpus/tsbneo_260228.d64")
WARN = re.compile(r"start tsb neo\? \(y/n\)", re.I)


def boot(v):
    demo_capture.wait_stable(v, 60, 1200)


def put_prg(v, prg):
    v.poke(0x0801, prg[2:], "ram")
    end = 0x0801 + len(prg) - 2
    for z in (0x2D, 0x2F, 0x31): v.poke(z, [end & 255, end >> 8], "ram")


def text(v):
    """The screen as one string (rows joined: the warning wraps at 40 columns), plus the rows for line checks."""
    t = demo_capture.grab(v).text()
    rows = [re.sub(r"^\s*\d+\|", "", l) for l in t.split("\n")[1:]]
    return "".join(r.ljust(40) for r in rows) + "\n" + t


def until(v, pat, maxf=1500, step=10):
    for _ in range(0, maxf, step):
        v.frames(step)
        t = text(v)
        if re.search(pat, t, re.I): return t
    return None


def detect_case(c):
    with vicemon.Vice(crt=CRT, d64=D64) as v:
        boot(v)
        put_prg(v, tsblist.make_prg(["1 END"] + c["prg"]))   # (the check is at RUN; END: nothing executes)
        v.type("run\r")
        t = until(v, r"start tsb neo\? \(y/n\)|ready\.\s*$|error", 600) or ""
        got = bool(WARN.search(t))
    want = neodetect.scan_ultra(tsblist.make_prg(c["prg"]))["neo"]
    return c["id"], got, want, c["neo"]


def detect(bad, jobs):
    cases = json.load(open(os.path.join(ROOT, "tests/detector/cases_ultra.json")))["cases"]
    with cf.ThreadPoolExecutor(jobs) as ex:
        for cid, got, model, exp in ex.map(detect_case, cases):
            ok = got == model == exp
            print(f"  {'ok  ' if ok else 'FAIL'} detect {cid:24} warning {'yes' if got else 'no '} (model "
                  f"{'yes' if model else 'no'}, expected {'yes' if exp else 'no'})")
            if not ok: bad.append(f"detect {cid}")


PROT_WANT = ["mc 42  1", "load res 234", "err 46 line 50", "reserved 7", "dpoke 3  2", "err 46 line 80",
             "err 46 line 85", "err 46 line 90", "err 46 line 95", "err 46 line 96", "ram8000 9", "rom 148"]


def mc_disk():
    """A scratch disk with B4MC (tests/u38/b4mc.a, loads to $A000-$A013) and B4BIG (256 RTS bytes, $A000-$A0FF)."""
    tmp = tempfile.mkdtemp(prefix="u38b4_")
    prg = os.path.join(tmp, "b4mc.prg")
    subprocess.run([os.environ.get("ACME", "acme"), "-f", "cbm", "-o", prg, os.path.join(ROOT, "tests/u38/b4mc.a")],
                   check=True)
    d64 = vicemon.blank_d64(os.path.join(tmp, "b4.d64"))
    c1541 = os.path.join(os.path.dirname(vicemon.find_vice()[0]), "c1541")
    subprocess.run([c1541, d64, "-write", prg, "b4mc"], check=True, capture_output=True)
    big = os.path.join(tmp, "b4big.prg")
    open(big, "wb").write(bytes([0x00, 0xA0]) + b"\x60" * 256)
    subprocess.run([c1541, d64, "-write", big, "b4big"], check=True, capture_output=True)
    return d64


def protect(bad):
    d64 = mc_disk()
    with vicemon.Vice(crt=CRT, d64=d64) as v:
        demo_capture.inject_and_run(v, os.path.join(ROOT, "tests/u38/b4prot.bas"))
        t = until(v, r"rom 148", 3000) or text(v)
        warned = bool(WARN.search(t))
    lines = [re.sub(r"^\s*\d+\|", "", l).strip() for l in t.split("\n")]
    for w in PROT_WANT:
        if w not in lines: bad.append(f"protect: line '{w}' missing")
    if warned: bad.append("protect: Neo-only warning for an Ultra-native program")
    print(f"  protect: {'ok' if not [b for b in bad if b.startswith('protect')] else 'FAIL'}: "
          + " | ".join(l for l in lines if l and not l.startswith(";"))[:400])
    with vicemon.Vice(crt=CRT, d64=D64) as v:        # the message itself
        boot(v)
        put_prg(v, tsblist.make_prg(["10 POKE 41019,1"]))
        v.type("run\r")
        t = until(v, r"error", 600) or ""
    if "?illegal ultra access  error in 10" not in t.lower(): bad.append("protect: no ?ILLEGAL ULTRA ACCESS ERROR IN 10")
    else: print("  protect: ?ILLEGAL ULTRA ACCESS  ERROR IN 10 (as TSB Neo prints its own errors)")


def reserve(bad):
    """Direct mode, as a user types it (a stock C64 and TSB Neo also leave VARTAB at the load's end after a direct-mode
    LOAD,8,1, so string expressions give ?OUT OF MEMORY until NEW; plain SYS and POKE work)."""
    def do(v, line, maxf=600):
        """Clear the screen (the CLR key: no string, so no ?OUT OF MEMORY), type the line, return its result."""
        v.type("\x93"); v.frames(10)
        v.type(line + "\r")
        t = until(v, re.escape(line) + r"[\s\S]*?(ready\.|\?[a-z ]+error)", maxf) or text(v)
        return t.lower().split(line)[-1]
    err = lambda r: "?illegal ultra access  error" in r
    def mc_run(v, tag):
        v.poke(0x033C, [0], "ram")
        r = do(v, "sys 40960:rem " + tag)
        return v.mem(0x033C, 0x033C, "ram")[0] == 42 and "error" not in r
    with vicemon.Vice(crt=CRT, d64=mc_disk()) as v:
        boot(v)
        if "error" in do(v, 'load"b4mc",8,1', 3000): bad.append("reserve: LOAD did not finish")
        if not mc_run(v, "1"): bad.append("reserve: SYS 40960 after LOAD\"B4MC\",8,1 did not run the code")
        if not err(do(v, "poke 40980,1")): bad.append("reserve: POKE 40980 beyond the loaded part did not error")
        do(v, "new")                                             # NEW keeps LOAD's reservation
        if not mc_run(v, "2"): bad.append("reserve: LOAD / NEW / SYS 40960 did not run the code without an error")
        do(v, 'load"b4big",8,1', 3000)                          # larger, then smaller: keeps the larger end
        do(v, 'load"b4mc",8,1:rem 2', 3000)
        do(v, "new:rem 2")
        if err(do(v, "poke 41215,1")): bad.append("reserve: a smaller LOAD after a larger one shrank the reservation")
        if not err(do(v, "poke 41216,1")): bad.append("reserve: POKE 41216 beyond the larger LOAD did not error")
        do(v, "mem reserve 2048")                                # MEM RESERVE / NEW keeps it
        do(v, "new:rem 3")
        if err(do(v, "poke 41019,1")): bad.append("reserve: MEM RESERVE 2048 / NEW / POKE 41019,1 gave an error")
        v.reset()                                                # a reset ends it
        boot(v)
        if not err(do(v, "poke 41019,1:rem 4")): bad.append("reserve: POKE 41019,1 after a reset did not error")
    print("  reserve: LOAD / SYS; LOAD / NEW / SYS; larger then smaller LOAD keeps the larger end; MEM RESERVE / NEW "
          "keeps it; reset ends it" if not [b for b in bad if b.startswith("reserve")] else "  reserve: FAIL")


def nocheck(bad):
    with vicemon.Vice(crt=CRT, d64=D64) as v:        # a Neo-only program: runs in Ultra, no warning
        boot(v)
        put_prg(v, tsblist.make_prg(NEO_PRG))
        v.type("run\r")
        t = until(v, r"in neo\s+\d+[\s\S]*ready\.", 1500) or text(v)
        memsiz = v.mem(0x37, 0x38, "ram")
    if WARN.search(t) or "tsb neo." in t.lower() or memsiz != bytes([0, 0xA0]) or "in neo" not in t.lower():
        bad.append("nocheck: a Neo-only program got the warning or did not run in Ultra")
    with vicemon.Vice(crt=CRT, d64=D64) as v:        # LOAD of a file calling TSB Neo's code: no warning
        boot(v)
        v.type('load"ext.dirselect",8,1\r')
        t = until(v, r"load[\s\S]*ready\.", 3000) or text(v)
    if WARN.search(t) or "ready." not in t.lower(): bad.append("nocheck: LOAD\"EXT.DIRSELECT\",8,1 warned or did not finish")
    print("  nocheck: Neo-only program RUN in Ultra and LOAD\"EXT.DIRSELECT\",8,1 without a warning" if not
          [b for b in bad if b.startswith("nocheck")] else "  nocheck: FAIL")


NEO_PRG = ['10 PRINT "IN NEO";PEEK($8A3F)', "20 PRINT FRE(0)"]


def switch(bad):
    ref = open(os.path.join(ROOT, "build/tsbneo_ref.bin"), "rb").read()
    with vicemon.Vice(crt=CRT, d64=D64) as v:        # Y
        boot(v)
        put_prg(v, tsblist.make_prg(NEO_PRG))
        v.type("run\r")
        if not until(v, WARN.pattern, 600): bad.append("switch: no warning")
        v.type("y")
        t = until(v, r"in neo\s+\d+[\s\S]*ready\.", 3000)
        ram = v.mem(0x8000, 0xBFFF, "ram")
        memsiz = v.mem(0x37, 0x38, "ram")
    if not t or "30719 basic bytes free" not in t.lower() or "in neo 22" not in t.lower():
        bad.append("switch Y: TSB Neo did not run the program"); t = t or ""
    n_run = t.split("\n", 1)[0].lower().count("in neo 22")
    if n_run != 1: bad.append("switch Y: the program ran %d times" % n_run)
    if ram != ref[:0x4000]: bad.append("switch Y: TSB Neo's code $8000-$BFFF differs from the released image")
    if memsiz != bytes([0, 0x80]): bad.append("switch Y: MEMSIZ not $8000")
    print("  switch Y: TSB Neo started, program RUN once, code $8000-$BFFF as released" if not
          [b for b in bad if b.startswith("switch Y")] else "  switch Y: FAIL")
    with vicemon.Vice(crt=CRT, d64=D64) as v:        # N
        boot(v)
        put_prg(v, tsblist.make_prg(NEO_PRG))
        v.type("run\r")
        until(v, WARN.pattern, 600)
        v.type("n")
        t = until(v, r"in neo\s+\d+[\s\S]*ready\.", 1500) or ""
        memsiz = v.mem(0x37, 0x38, "ram")
    if memsiz != bytes([0, 0xA0]) or "in neo" not in t.lower(): bad.append("switch N: not run in Ultra")
    else: print("  switch N: run in Ultra (MEMSIZ $A000)")
    big = ['10 A=PEEK($8A3F):PRINT "BIG RUN"'] + ["%d REM %s" % (20 + i, "X" * 240) for i in range(130)]
    p = tsblist.make_prg(big)
    with vicemon.Vice(crt=CRT, d64=D64) as v:        # too large
        boot(v)
        put_prg(v, p)
        v.type("run\r")
        t = until(v, r"big run", 1500) or text(v)
        memsiz = v.mem(0x37, 0x38, "ram")
    if memsiz != bytes([0, 0xA0]): t = ""
    print(f"  too large ({len(p) - 2} bytes): " + ("warning without Y, run in Ultra" if "too large for tsb neo" in
                                                    t.lower() and "big run" in t.lower() else "FAIL"))
    if "too large for tsb neo" not in t.lower() or "big run" not in t.lower() or WARN.search(t):
        bad.append("too large: no plain warning / not run in Ultra")


def load(bad):
    with vicemon.Vice(crt=CRT, d64=D64) as v:
        boot(v)
        put_prg(v, tsblist.make_prg(['10 PRINT "KEPT"']))
        v.type('load"ext.dirselect",8,1\r')
        if not until(v, WARN.pattern, 3000): bad.append("load: no warning at LOAD of EXT.DIRSELECT"); return
        v.type("y")
        t = until(v, r"tuned[\s\S]*ready\.", 3000) or ""
        v.frames(100)
        v.type("run\r")
        t2 = until(v, r"kept", 600) or ""
    if "30719 basic bytes free" not in t.lower(): bad.append("load Y: TSB Neo did not start")
    elif re.search(r"\nrun", t.lower()): bad.append("load Y: RUN after a direct-mode LOAD")
    if "kept" not in t2.lower(): bad.append("load Y: the BASIC program was not kept")
    print("  load: warning at LOAD\"EXT.DIRSELECT\",8,1; Y: TSB Neo, program kept, not RUN" if not
          [b for b in bad if b.startswith("load")] else "  load: FAIL")


def main(a):
    jobs, parts = 6, []
    while a:
        x = a.pop(0)
        if x in ("--video", "--kernal", "--dos"): os.environ["C64_" + x[2:].upper()] = a.pop(0)
        elif x == "-j": jobs = int(a.pop(0))
        else: parts.append(x)
    if not os.path.exists(CRT) or not os.path.exists(D64):
        print("SKIP u38_b4: build/u38_spike.crt or the TSB Neo disk missing"); return 0
    demo_capture.CRT_NAME = "u38_spike"; demo_capture.NEO_LOOK = True
    bad = []
    neocheck = os.environ.get("U38_NEOCHECK", "0") not in ("", "0")
    for p in parts or (["protect", "reserve", "detect", "switch", "load"] if neocheck else ["protect", "reserve", "nocheck"]):
        globals()[p](bad, jobs) if p == "detect" else globals()[p](bad)
    m = vicemon.machine_name()
    for b in bad: print("  FAIL " + b)
    print(("PASS" if not bad else "FAIL") + f" u38_b4 ({m})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
