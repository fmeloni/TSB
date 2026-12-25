#!/usr/bin/env python3
"""TSB Ultra: every reset returns to Ultra's look (Fafa, 13 Dec).

  tests/u38_reset.py [--video pal|ntsc] [--kernal stock|jiffy] [--dos stock|jiffy] [--crt FILE] [--only TEXT]

Paths: power-on, power cycle, reset button (reset line), SYS 64738 (direct mode, in a program, from HIRES), COLD, and
RUN/STOP+RESTORE (at READY., in a BASIC loop, inside a TSB command, with HIRES on); BRK, which shares sbrk. Before each path (except power-on)
the test spoils the state: border 2, background 0, text 1, upper-case set, C= + SHIFT unlocked. After it:
  - border 6, background 6, text 15 ($0286, and colour RAM where READY. stands), lower/upper-case set ($D018 bit 1),
    C= + SHIFT locked ($0291 bit 7), text screen at $0400, BASIC memory $A000
  - start-up screen (rows 1, 3, 4 with capitals, "ready." in lower case on row 6); RUN/STOP+RESTORE: "ready." on a
    cleared screen, no start-up text, the BASIC program kept, sbrk's flags clear ($D4, mobbew $C5B4, gmemflag $C5B3)
  - TSB still works: PRINT $FF + DIV(9,2) gives 259, so TSB's vectors and the bank switching are in place
RESTORE is simulated at the CPU level (VICE's monitor has no key matrix): the NMI's stack frame is pushed and the
CPU goes on at the NMI vector; STOP is put into $91 when TSB Neo's handler asks for it ($FFE1). The NMI lands in the
code that was running when the last IRQ came, i.e. the program itself, not the IRQ handler."""
import os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import vicemon, demo_capture  # noqa: E402

ROWS = {1: "     *** COMMODORE 64 TSB ULTRA ***", 3: " 64K RAM SYSTEM 38911 BASIC BYTES FREE",
        4: "      8192 ULTRA MEMORY BYTES FREE", 6: "ready."}


def spoil(v):
    v.poke(0xD020, [2], "io"); v.poke(0xD021, [0], "io"); v.poke(0xD018, [0x15], "io")
    v.poke(0x0286, [1], "ram"); v.poke(0x0291, [0], "ram")


def restore(v):
    """RUN/STOP+RESTORE in the interrupted main program. Returns the address the NMI interrupted."""
    v.frames(1)                      # stopped at the KERNAL IRQ entry
    pc = v.irq_return_pc()
    cid = v.checkpoint(pc); v.resume(); at = v.wait_stopped(); v.delete_checkpoint(cid)
    assert at == pc, (hex(at), hex(pc))
    r = v.registers(); sp = r[4] & 0xFF
    for b in (pc >> 8, pc & 0xFF, r[5] & 0xEF):
        v.poke(0x0100 + sp, [b], "ram"); sp = (sp - 1) & 0xFF
    vec = v.mem(0xFFFA, 0xFFFB, "cpu")
    v.set_register(4, sp); v.set_register(5, r[5] | 4); v.set_register(3, vec[0] | vec[1] << 8)
    if not v.run_until(0xFFE1, 50): raise RuntimeError("RESTORE: TSB's NMI handler did not ask for STOP")
    v.poke(0x91, [0x7F], "ram")
    return pc


def check(name, v, st, bad, start=True, prog=None):
    n0 = len(bad)
    def want(c, t):
        if not c: bad.append(f"{name}: {t}")
    ram, l = st.ram, st.lines()
    want((st.vic[7], st.vic[8]) == (6, 6), f"border/background {st.vic[7]}/{st.vic[8]}, want 6/6")
    want(ram[0x0286] == 15, f"text colour {ram[0x0286]}, want 15")
    want(st.d018 & 2, f"upper-case set ($D018 = ${st.d018:02X})")
    want(ram[0x0291] & 0x80, "C= + SHIFT not locked ($0291)")
    want(st.screen_addr == 0x400 and not st.bitmap_on, "not the text screen at $0400")
    want(ram[0x37] | ram[0x38] << 8 == 0xA000, "MEMSIZ is not $A000")
    want(all(c == 15 for c in st.color), "colour RAM not 15 everywhere")
    if start:
        for r, t in ROWS.items(): want(l[r] == t, f"row {r} {l[r]!r}")
    else:
        want("ready." in l[:4] and not any("ULTRA" in x or "COMMODORE" in x for x in l), f"screen {[x for x in l if x]}")
        want(not (ram[0xD4] or ram[0xC5B4] or ram[0xC5B3]), "sbrk's flags ($D4, mobbew, gmemflag) not clear")
        if prog: want(ram[0x0801:0x0801 + len(prog)] == prog, "BASIC program changed")
    v.type("\x93print $ff+div(9,2)\r")
    v.frames(60)
    t = demo_capture.wait_stable(v, 30, 600)[2].lines()
    want(any(x.strip() == "259" for x in t), f"TSB does not work afterwards: {[x for x in t if x]}")
    print(f"  {'ok  ' if len(bad) == n0 else 'FAIL'} {name}")


def settle(v, frames=400):
    v.frames(frames)
    return demo_capture.wait_stable(v, 60, 1200)[2]


def main(a):
    crt, only = os.path.join(ROOT, "build/u38_spike.crt"), None
    while a:
        x = a.pop(0)
        if x in ("--video", "--kernal", "--dos"): os.environ["C64_" + x[2:].upper()] = a.pop(0)
        elif x == "--crt": crt = a.pop(0)
        elif x == "--only": only = a.pop(0)
    if not os.path.exists(crt): print("SKIP u38_reset: %s missing" % crt); return 0
    print(f"machine: {vicemon.machine_name()}")
    bad = []

    def typed(t): return lambda v: v.type(t)

    # name, typed before (program or mode), typed after spoiling / action, start-up screen expected
    cases = [("power-on", None, None, True),
             ("power cycle", None, lambda v: v.reset(hard=True), True),
             ("reset button", None, lambda v: v.reset(), True),
             ("SYS 64738", None, typed("sys 64738\r"), True),
             ("SYS 64738 in a program", "10 sys 64738\r", typed("run\r"), True),
             ("SYS 64738 from HIRES", "10 hires 1,0:sys $fce2\r", typed("run\r"), True),
             ("COLD", None, typed("cold\r"), True),
             ("BRK in machine code", "10 rem keep\r", typed("poke 828,0:sys 828\r"), False),
             ("RUN/STOP+RESTORE at ready.", "10 rem keep\r", restore, False),
             ("RUN/STOP+RESTORE in a BASIC loop", "10 goto 10\rrun\r", restore, False),
             ("RUN/STOP+RESTORE inside PAUSE", "10 pause 3000\rrun\r", restore, False),
             ("RUN/STOP+RESTORE with HIRES on", "10 hires 1,0:plot 5,5,1\r20 goto 20\rrun\r", restore, False)]
    for name, before, act, start in cases:
        if only and only not in name: continue
        try:
            with vicemon.Vice(crt=crt, timeout=300) as v:
                st = settle(v, 100)
                prog = None
                if act:
                    if before: v.type(before); v.frames(200)
                    spoil(v)
                    prog = v.mem(0x0801, 0x0808, "ram") if before else None
                    pc = act(v)
                    st = settle(v)
                    if pc: name += f" (at ${pc:04X})"
                check(name, v, st, bad, start, prog)
        except (RuntimeError, TimeoutError, AssertionError) as e:
            bad.append(f"{name}: {e!r}"); print(f"  FAIL {name}")
    for b in bad: print("  FAIL " + b)
    print(("PASS" if not bad else "FAIL") + f" u38_reset ({vicemon.machine_name()})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
