#!/usr/bin/env python3
"""B3 point 6 (decision 6, 29 Nov): the RAM under the BASIC ROM ($A000-$BFFF) stays free for the user on TSB Ultra.

tests/u38/a000.a is assembled to a PRG at $A000 and put on a fresh disk; tests/u38/a000.bas loads it with
LOAD"A000",8,1, calls it through a stub at $033C ($01 = $36: BASIC ROM out, cartridge off) while TSB's IRQ work runs
(FLASH) and the code itself re-arms CIA 2 timer NMIs (through TSB Neo's NMI handler), then POKEs into $A000-$BFFF
and reads back with MEMPEEK. Checks: the machine code finished ($A1FF = $5A after 512 rounds), its code bytes are
unchanged, IRQs and NMIs were taken while it ran with the cartridge off (cartst), the POKE/MEMPEEK values, and BASIC
memory is unchanged (MEMSIZ $A000). Usage: u38_ultra_ram.py [--video pal|ntsc] [--kernal ..] [--dos ..]
"""
import os, re, struct, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import vicemon, demo_capture, neoprofile  # noqa: E402

CRT = os.path.join(ROOT, "build/u38_spike.crt")
LBL = os.path.join(ROOT, "build/u38/fl/img.lbl")


def labels(p):
    d = {}
    for ln in open(p):
        m = re.match(r"\s*([A-Za-z_][\w.]*)\s*=\s*\$([0-9a-fA-F]+)", ln)
        if m: d[m.group(1)] = int(m.group(2), 16)
    return d


def main(a):
    while a:
        x = a.pop(0)
        if x in ("--video", "--kernal", "--dos"): os.environ["C64_" + x[2:].upper()] = a.pop(0)
    if not os.path.exists(CRT):
        print("SKIP u38_ultra_ram: build/u38_spike.crt missing (make build)"); return 0
    L = labels(LBL)
    tmp = tempfile.mkdtemp(prefix="u38ram_")
    prg = os.path.join(tmp, "a000.prg")
    subprocess.run([os.environ.get("ACME", "acme"), "-f", "cbm", "-o", prg, os.path.join(ROOT, "tests/u38/a000.a")],
                   check=True)
    d64 = vicemon.blank_d64(os.path.join(tmp, "ram.d64"))
    c1541 = os.path.join(os.path.dirname(vicemon.find_vice()[0]), "c1541")
    subprocess.run([c1541, d64, "-write", prg, "a000"], check=True, capture_output=True)
    code = open(prg, "rb").read()[2:]
    bad = []

    def cp(v, addr, cond=None):
        b = v.cmd(0x12, struct.pack("<HHBBBB", addr, addr, 0, 1, 4, 0)); cid = struct.unpack("<I", b[:4])[0]
        if cond: v.cmd(0x22, struct.pack("<IB", cid, len(cond)) + cond)
        return cid
    with vicemon.Vice(crt=CRT, d64=d64, d64rw=True, timeout=600) as v:
        demo_capture.inject_and_run(v, os.path.join(ROOT, "tests/u38/a000.bas"))
        ids = {"IRQs taken with the cartridge off and $01 bit 0 clear (cartst)": cp(v, L["cs_off"]),
               "NMIs through Ultra's NMI entry (u_nmi)": cp(v, L["u_nmi"]),
               "IRQs through Ultra's IRQ entry (u_irq)": cp(v, L["u_irq"])}
        ok, used, st = demo_capture.wait_stable(v, 30, 6000, until_end=True)
        n = {k: neoprofile.cp_hits(v, i) for k, i in ids.items()}
        text = st.text().lower()
        mem = v.mem(0xA000, 0xBFFF, "ram")
        memsiz = v.mem(0x37, 0x38, "ram")
    for k, x in n.items(): print(f"  {k:66} {x:6}")
    lines = [l.strip() for l in text.split("\n")]
    print("  screen: " + " | ".join(l for l in lines if l and not l.startswith(";"))[:300])
    if not ok: bad.append("program did not end")
    if not any(re.search(r"mc 90  2  32\b", l) for l in lines): bad.append("machine code result (want: mc 90 2 32)")
    if not any(re.search(r"poke 32640  77  88\b", l) for l in lines): bad.append("POKE/MEMPEEK result")
    if not any(re.search(r"basic-1  40960\b", l) for l in lines): bad.append("BASIC memory changed")
    if bytes(mem[:len(code)]) != code: bad.append("machine code bytes at $A000 changed")
    if mem[0x1FF] != 0x5A or mem[0x1F1] != 2: bad.append("machine code state at $A1F0-$A1FF")
    if mem[0x1000] != 88 or mem[0x1FFF] != 77: bad.append("POKE into $B000/$BFFF not in RAM")
    if (memsiz[0] | memsiz[1] << 8) != 0xA000: bad.append("MEMSIZ is not $A000")
    if n["IRQs taken with the cartridge off and $01 bit 0 clear (cartst)"] < 20: bad.append("too few IRQs in the machine code")
    if n["NMIs through Ultra's NMI entry (u_nmi)"] < 20: bad.append("too few NMIs")
    for x in bad: print("  FAIL " + x)
    print(("PASS" if not bad else "FAIL") + f" u38_ultra_ram ({vicemon.machine_name()})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
