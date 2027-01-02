#!/usr/bin/env python3
"""TSB Ultra repairs itself after a program called the KERNAL's RESTOR (Fafa, 1 Jan 2027; found with the SD2IEC browser FB64).

  tests/u38_repair.py [--video pal|ntsc] [--kernal stock|jiffy] [--dos stock|jiffy] [--crt FILE] [--only TEXT] [--neo]

At the return to direct mode TSB's IRQ vector is set whatever $0314 holds, as in TSB Neo. At the return to direct mode and at
RUN, each of TSB's KERNAL vectors ($0314 IRQ, $0316 BRK, $0318 NMI, $0330 LOAD, $0332
SAVE) that holds its ROM default gets Ultra's value again; any other value stays. If one was repaired: border 6,
background 6, text 15, lower/upper case, C= + SHIFT locked, without clearing the screen. Cases:
  - the "ready." line itself is in colour 15 (the check also runs in the $0300 handler, before READY. is printed; Fafa, 2 Jan
    2027): RESTOR + CINT + SYS 58235 (the BASIC warm start $E37B, as a file browser exits), end of a program, errors;
    when ON ERROR goes on with the program nothing is repaired until it ends
  - inventory: after power-on exactly these five vectors of $0314-$0333 differ from the ROM's RESTOR table ($FD30)
  - RESTOR + CINT in direct mode, then RUN/STOP+RESTORE; RESTOR alone: the text on the screen stays
  - RESTOR + CINT in a program, then RUN of a program with FLASH / PLAY; RESTOR and RUN with no ready. between them
    (one direct line, and inside a program): TSB's interrupt features work
  - a program's own IRQ handler runs until the program ends and is replaced at ready. as in TSB Neo; that alone never brings
    the look back (colours, character set, lock as the program or the user left them); after RESTOR it does
  - at RUN an own IRQ handler stays; a program's own NMI vector stays also at ready.
  - POKE 53280,0:POKE 53281,0 in direct mode: the colours stay
  - TSB.HSG's split screen left on at the end of a program: TSB's IRQ again, and the program runs a second time
  - limit: a program that also resets the BASIC vectors (JSR $E453) ends Ultra; the reset button brings it back. SYS 64738
    gives a stock C64 then (nothing of Ultra sees the SYS, and the cartridge is off)
--neo: records the same RESTOR + CINT on TSB Neo's CRT (build/TSBneo.crt): not repaired."""
import os, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
import vicemon, demo_capture, u38_reset  # noqa: E402

D64 = os.path.join(ROOT, "corpus/tsbneo_260228.d64")
OURS = {0x314, 0x316, 0x318, 0x330, 0x332}
OWN = 0x033C            # the test's IRQ handler: inc $02A7 : jmp $EA31; installer at $0344
OWN_IRQ = ("10 fori=0to20:readx:poke828+i,x:next\n"
           "20 data 238,167,2,76,49,234,0,0,120,169,60,141,20,3,169,3,141,21,3,88,96\n")


def words(v, a, n): b = v.mem(a, a + 2 * n - 1, "cpu"); return [b[2 * i] | b[2 * i + 1] << 8 for i in range(n)]
def vectors(v): return dict(zip(range(0x314, 0x334, 2), words(v, 0x314, 16)))
def defaults(v): return dict(zip(range(0x314, 0x334, 2), words(v, 0xFD30, 16)))


def look(v):
    return (v.mem(0xD020, 0xD020, "io")[0] & 15, v.mem(0xD021, 0xD021, "io")[0] & 15, v.mem(0x286, 0x286, "ram")[0],
            v.mem(0xD018, 0xD018, "io")[0] >> 1 & 1, v.mem(0x291, 0x291, "ram")[0] >> 7)


ULTRA, STOCK = (6, 6, 15, 1, 1), (14, 6, 14, 0, 0)      # border, background, text, lower case, lock


def program(v, text, run=True):
    """The program text (one line each) into memory, as typed; RUN. Waits for ready. unless run is a command line."""
    with tempfile.NamedTemporaryFile("w", suffix=".bas", delete=False) as f: f.write(text)
    demo_capture.NEO_LOOK = False
    try:
        if run: demo_capture.inject_and_run(v, f.name)
        else:
            prg = demo_capture.tsblist.make_prg([l for l in text.split("\n") if l.strip()])
            v.poke(0x0801, prg[2:], "ram"); end = 0x0801 + len(prg) - 2
            for z in (0x2D, 0x2F, 0x31): v.poke(z, [end & 255, end >> 8], "ram")
    finally: os.unlink(f.name)


def boot(crt, **kw):
    v = vicemon.Vice(crt=crt, timeout=400, **kw)
    v.__enter__(); u38_reset.settle(v, 100); return v


def changes(v, grab, n=90):
    """How many different values grab() takes over n frames."""
    s = set()
    for _ in range(n): v.frames(1); s.add(bytes(grab()))
    return len(s)


def text_on(v): return [x.strip() for x in demo_capture.grab(v).lines() if x.strip()]


def main(a):
    crt, only, neo = os.path.join(ROOT, "build/u38_spike.crt"), None, False
    while a:
        x = a.pop(0)
        if x in ("--video", "--kernal", "--dos"): os.environ["C64_" + x[2:].upper()] = a.pop(0)
        elif x == "--crt": crt = a.pop(0)
        elif x == "--only": only = a.pop(0)
        elif x == "--neo": neo, crt = True, os.path.join(ROOT, "build/TSBneo.crt")
    if not os.path.exists(crt): print("SKIP u38_repair: %s missing" % crt); return 0
    print(f"machine: {vicemon.machine_name()}")
    bad, want = [], []

    def need(c, t):
        if not c: want.append(t)

    def repaired(v, b0, what=""):
        now = vectors(v)
        need(now == b0, what + "vectors " + str({hex(k): hex(x) for k, x in now.items() if x != b0[k]}))
        need(look(v) == ULTRA, what + f"look {look(v)}")

    def restore_look(v):
        u38_reset.restore(v); st = u38_reset.settle(v)
        l = st.lines()
        need(look(v) == ULTRA, f"after RUN/STOP+RESTORE: look {look(v)}")
        need("ready." in l[:4] and not any("BASIC" in x.upper() for x in l), f"after RUN/STOP+RESTORE: {[x for x in l if x]}")

    def c_inventory(v, b0):
        d = defaults(v)
        need({k for k in b0 if b0[k] != d[k]} == OURS, "vectors unlike the ROM's: " + str([hex(k) for k in b0 if b0[k] != d[k]]))

    def c_direct(v, b0):
        v.type("sys 65418:sys 65409\r"); u38_reset.settle(v, 100)
        repaired(v, b0); restore_look(v)
        need(vectors(v) == b0, "vectors after RUN/STOP+RESTORE")

    def ready_line(v, also=()):
        """The last "ready." on the screen, and the lines of also, are in colour 15 (colour RAM)."""
        st = demo_capture.grab(v); l = st.lines()
        rows = [i for i, x in enumerate(l) if x.strip() == "ready."]
        need(rows, f"no ready. on the screen: {[x for x in l if x.strip()]}")
        for t in also:
            k = [i for i, x in enumerate(l) if t in x]; need(k, f"no {t!r} on the screen"); rows = rows + k
        for i in rows:
            c = {st.color[40 * i + k] & 15 for k in range(40) if l[i][k:k + 1].strip()}
            need(c == {15}, f"row {i} {l[i].strip()!r} in colour {sorted(c)}, 15 expected")

    def c_warm(v, b0):                  # RESTOR, CINT, BASIC warm start: the way a file browser exits
        v.type("sys 65418:sys 65409:sys 58235\r"); u38_reset.settle(v, 100)
        repaired(v, b0); ready_line(v); restore_look(v)

    def c_end(v, b0):
        program(v, "10 sys 65418:sys 65409\n"); v.watch = None; u38_reset.settle(v, 60)
        repaired(v, b0); ready_line(v)

    def c_error(v, b0):                 # an error ends the program: number and message as usual, both in colour 15
        for cmd, msg in (("goto 9", "undef'd statement"), ("print div(1,0)", "division by zero"), ("mob set 9", "?bad mode")):
            program(v, f"10 sys 65418:sys 65409\n20 {cmd}\n"); v.watch = None; u38_reset.settle(v, 60)
            repaired(v, b0, cmd + ": "); ready_line(v, also=(msg, ))

    def c_onerror(v, b0):               # ON ERROR goes on with the program: nothing is repaired before it ends
        program(v, OWN_IRQ + "30 on error:goto 100\n40 sys 65418:sys 65409:sys 836\n50 goto 9\n"
                "100 poke 681,peek(646):poke 682,peek(788)\n110 no error\n"); v.watch = None; u38_reset.settle(v, 60)
        x = v.mem(0x2A9, 0x2AA, "ram")
        need(list(x) == [14, OWN & 255], f"in the ON ERROR part: text colour, $0314 = {list(x)}")
        repaired(v, b0); ready_line(v)

    def c_noclear(v, b0):
        v.type('print "keep me"\r'); v.frames(60)
        u38_reset.spoil(v); v.type("sys 65418\r"); u38_reset.settle(v, 100)
        repaired(v, b0); need("keep me" in text_on(v), f"screen was cleared: {text_on(v)}")

    def c_cint_only(v, b0):
        v.type("sys 65409\r"); u38_reset.settle(v, 100)
        need(vectors(v) == b0, "vectors"); need(look(v) == STOCK, f"CINT alone: look {look(v)}, the stock one expected")

    FLASH = '100 print chr$(147);"flash me":flash 15,5\n110 goto 110\n'
    PLAY = ('100 vol 15:envelope 1,5,1,13,9:envelope 2,6,1,12,8:envelope 3,1,1,1,1\n'
            '110 wave 1,$40,$0800:wave 2,$20:wave 3,$10\n120 music 8,"c4d4e4f4g4a4b4"\n130 play 2\n140 goto 140\n')

    def flashing(v):
        v.frames(60); n = changes(v, lambda: v.mem(0x400, 0x407, "ram"))
        need(n >= 2, "FLASH does not flash")

    def playing(v):
        """Notes come from TSB's IRQ handler: voice 1's frequency registers ($D400/$D401, last write) change."""
        for _ in range(1500):               # the first note (gate bit): WAVE, MUSIC... take a while
            v.frames(1)
            if v.mem(0xD404, 0xD404, "io")[0] & 1: break
        n = changes(v, lambda: v.mem(0xD400, 0xD401, "io"), 300)
        need(n >= 3, f"PLAY does not play ({n} different frequencies)")

    def c_prog_then_run(body, chk):
        def f(v, b0):
            program(v, "10 sys 65418:sys 65409\n"); v.watch = None
            u38_reset.settle(v, 60); repaired(v, b0)
            program(v, body); v.watch = None; chk(v)
        return f

    def c_line_run(body, chk):        # no ready. between RESTOR and RUN: the RUN hook
        def f(v, b0):
            program(v, body, run=False); v.type("sys 65418:run\r"); chk(v)
            need(vectors(v) == b0, "vectors while the program runs")
            need(look(v) == ULTRA, f"look {look(v)}")
        return f

    def c_inner_run(v, b0):
        program(v, "10 if peek(680)=1 then 100\n20 poke 680,1:sys 65418:sys 65409:run\n" + FLASH); v.watch = None
        v.frames(30); flashing(v); need(vectors(v) == b0, "vectors while the program runs")

    def counter(v): return v.mem(0x2A7, 0x2A7, "ram")[0]

    def replaced(v, b0, lk):
        need(vectors(v) == b0, f"at ready.: $0314 = ${vectors(v)[0x314]:04X}, TSB's IRQ expected")
        need(look(v) == lk, f"at ready.: look {look(v)}, expected {lk}")
        x = counter(v); v.frames(20); need(counter(v) == x, "the program's IRQ handler still runs at ready.")

    SPOILED = (2, 0, 1, 0, 0)           # u38_reset.spoil

    def c_own_irq(v, b0):
        u38_reset.spoil(v)
        program(v, OWN_IRQ + "30 poke 679,0:sys 836:for i=1 to 500:next\n"); v.watch = None; u38_reset.settle(v, 100)
        need(counter(v) > 10, f"the handler did not run during the program ({counter(v)})")
        replaced(v, b0, SPOILED)

    def c_own_irq_run(v, b0):           # RUN keeps the ROM-default rule: an own handler set in the same line stays
        program(v, OWN_IRQ); v.watch = None; u38_reset.settle(v, 60); u38_reset.spoil(v)
        program(v, "10 goto 10\n", run=False); v.type("sys 836:run\r"); v.frames(60)
        need(vectors(v) == {**b0, 0x314: OWN}, f"while running: $0314 = ${vectors(v)[0x314]:04X}")
        need(look(v) == SPOILED, f"RUN changed the look: {look(v)}")

    def c_own_irq_restor(v, b0):
        program(v, OWN_IRQ + "30 sys 65418:sys 65409:sys 836\n"); v.watch = None; u38_reset.settle(v, 60)
        replaced(v, b0, ULTRA)

    def c_colours(v, b0):
        v.type("poke 53280,0:poke 53281,0\r"); u38_reset.settle(v, 60)
        v.type('print "x"\r10 end\rrun\r'); v.frames(100); u38_reset.settle(v, 60)
        need(look(v) == (0, 0, 15, 1, 1), f"look {look(v)}"); need(vectors(v) == b0, "vectors")

    def c_own_nmi(v, b0):
        u38_reset.spoil(v)
        v.type("poke 792,193\r"); u38_reset.settle(v, 60)        # $xxC1: a common "RESTORE off"
        need(vectors(v) == {**b0, 0x318: b0[0x318] & 0xFF00 | 193}, "the program's NMI vector was changed")
        need(look(v) == (2, 0, 1, 0, 0), f"nothing was repaired, but the look changed: {look(v)}")

    def c_hsg(v, b0):
        p = ('10 graphics\n20 poke 53280,6\n30 \\h\n50 \\is,10,20:\\i1\n55 on=vectorz\n60 for i=1 to 300:next\n')
        p = p.replace("55 on=vectorz\n", "")
        for k in (1, 2):
            program(v, p); v.watch = None; seen = False
            for _ in range(900):
                v.frames(2); x = vectors(v)[0x314]
                seen |= x == 0x7997
                if seen and x != 0x7997: break
            need(seen, f"run {k}: TSB.HSG's handler never installed")
            u38_reset.settle(v, 100); need(vectors(v) == b0, f"run {k}: $0314 = ${vectors(v)[0x314]:04X} at ready.")
        v.type("\x93print div(9,2)\r"); v.frames(100); need("4" in text_on(v), f"after two runs: {text_on(v)}")

    def c_limit(v, b0):
        v.type("sys 58451\r"); v.frames(100)       # $E453: $0300-$030B
        v.type("\x93print div(9,2)\r"); v.frames(100)
        need("4" not in text_on(v), "TSB still works after $E453?")
        v.type("sys 64738\r"); st = u38_reset.settle(v)
        l = "\n".join(st.lines()).upper(); ultra = "TSB ULTRA" in l
        print("       (SYS 64738 after $E453 gives " + ("TSB Ultra)" if ultra else "a stock C64)" if "38911 BASIC" in l else f"?? {l!r})"))
        need(not ultra and "38911 BASIC" in l, "SYS 64738 after $E453: not a stock C64 (documented limit changed?)")
        v.reset(); u38_reset.check("  the reset button afterwards", v, u38_reset.settle(v), want)

    def n_direct(v, b0):
        d = defaults(v); v.type("sys 65418:sys 65409\r"); u38_reset.settle(v, 100); now = vectors(v)
        print("       TSB Neo after RESTOR + CINT: stock vectors " + str([f"${k:04X}" for k in OURS if now[k] == d[k]]) +
              f", look {look(v)}")
        need(look(v) == STOCK and {k for k in OURS if now[k] == d[k]} == OURS - {0x314}, "TSB Neo: other than recorded")
        u38_reset.restore(v); u38_reset.settle(v); now = vectors(v)
        print("       then RUN/STOP+RESTORE: look " + str(look(v)) + ", stock vectors " +
              str([f"${k:04X}" for k in OURS if now[k] == d[k]]))

    cases = [("inventory", c_inventory, {}), ("RESTOR + CINT in direct mode", c_direct, {}),
             ("RESTOR + CINT + BASIC warm start ($E37B): ready. in colour 15", c_warm, {}),
             ("RESTOR + CINT in a program: ready. in colour 15", c_end, {}),
             ("RESTOR + CINT, then an error: message and ready. in colour 15", c_error, {}),
             ("RESTOR + CINT, then ON ERROR: the program goes on unchanged", c_onerror, {}),
             ("RESTOR keeps the screen text", c_noclear, {}), ("CINT alone: no vector, no repair", c_cint_only, {}),
             ("program with RESTOR + CINT, then FLASH", c_prog_then_run(FLASH, flashing), {}),
             ("program with RESTOR + CINT, then PLAY", c_prog_then_run(PLAY, playing), {}),
             ("SYS 65418:RUN in one line, FLASH", c_line_run(FLASH, flashing), {}),
             ("SYS 65418:RUN in one line, PLAY", c_line_run(PLAY, playing), {}),
             ("RESTOR and RUN inside a program, FLASH", c_inner_run, {}),
             ("own IRQ handler is replaced at ready. as in TSB Neo, colours unchanged", c_own_irq, {}),
             ("own IRQ handler stays at RUN", c_own_irq_run, {}),
             ("own IRQ handler after RESTOR: replaced, look back", c_own_irq_restor, {}),
             ("POKE 53280,0:POKE 53281,0 in direct mode: colours stay", c_colours, {}),
             ("own NMI vector stays", c_own_nmi, {}),
             ("TSB.HSG split screen, program run twice", c_hsg, {"d64": D64}),
             ("BASIC vectors reset too ($E453): limit", c_limit, {})]
    if neo: cases = [("TSB Neo: RESTOR + CINT", n_direct, {})]
    for name, f, kw in cases:
        if only and only not in name: continue
        if kw and not os.path.exists(D64): print(f"  SKIP {name}: {os.path.relpath(D64, ROOT)} missing"); continue
        want.clear()
        try:
            v = boot(crt, **kw)
            try: f(v, vectors(v))
            finally: v.close()
        except (RuntimeError, TimeoutError, AssertionError, OSError) as e: want.append(repr(e))
        print(f"  {'FAIL' if want else 'ok  '} {name}")
        bad += [f"{name}: {w}" for w in want]
    for b in bad: print("  FAIL " + b)
    print(("PASS" if not bad else "FAIL") + f" u38_repair{' --neo' if neo else ''} ({vicemon.machine_name()})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
