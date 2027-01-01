#!/usr/bin/env python3
"""Ultra source generator (phase B2): TSB Neo's source with every crossing routed through the layout-H stubs.

Usage: u38gen.py b21 <outdir>      B2.1 speed spike: TSB Neo stays in RAM at $8000-$CFFF, same addresses
                                   (every replacement has the size of what it replaces); thunks, common block and
                                   the RAM core image at $6000-$7FFF; MEMSIZ $6000.
       u38gen.py report             print the classification (what is routed where) and the hot-helper closure.

What is routed (reports/B2-spike.md, "B2.1"):
  - JSR to the BASIC ROM ($A000-$BFFF, and the BASIC part of the KERNAL ROM $E000-$E4D2) -> RC thunk
  - JMP to those -> RX thunk (exit); JMP ($A002) -> RX to $E37B
  - JSR/JMP between Neo's regions $8000-$9FFF (core, bank 1), $A000-$BFFF (commands, bank 2) and
    $C000-$CFFF (bank 4) -> FC/FJ thunk (far call / far jump), unless the target lies in the closure of the hot
    helpers (copied into every bank in layout H, so the call stays in the bank)
  - command dispatch table entries (sprtab, RTS dispatch) to another region -> FJ thunk
  - jsr basromein / jsr basromaus -> "lda #$36 : nop" (4 cycles, same size, A = the port value Neo expects);
    jmp basromein/aus -> lda #$36 : rts
  - the six BASIC vectors, LOAD/SAVE, IRQ, NMI, BRK -> entry stubs in $DFxx
  - TSB's ROM-call helper pspeibe (jsr $54) -> RC through the target in $55/$56
  - reads of the BASIC ROM's error table $A326/$A327 -> read helper (cold)
"""
import collections, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import neoinventory, neoprofile  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "TSBneo", "tsbneo.a")
BANK = {"8000": 1, "A000": 2, "C000": 4}
# B1 hot helpers (tools/ultra38model.py over tests/bench): copied into every bank in layout H
HOT = ["vglae", "kerromaus", "inca6a7", "mkline", "endsmb", "l20pl40", "l23pl40", "incbasbz", "bef0", "sfrmevl",
       "sgetbytc", "sgetadr", "cgoto1", "sgoto1", "basromaus", "cgoto0", "a8a9bogm"]
COPY_MAX = int(os.environ.get("U38_COPY_MAX", "32"))
# routines that unwind the caller's stack frame (pla/pla) or return to the caller's caller: they must run in the
# caller's bank, so they are copied into every bank that calls or jumps to them (B3: the "both ways" jump targets)
FORCE_COPY = ["useready", "onkey1", "onkey2", "scd5"]
# jump targets whose only rts is TSB's dispatch (pha/pha/rts): far jumps are correct (checked by hand, B3)
EXIT_ONLY = ["sintprt0", "mve3"]   # mve3: its rts (after falling into mvea) is not reached from INSERT [Likely]
# TSB Neo's variables in its code area, moved to RAM at $C7xx in the flash build (not tables to copy)
RAMVARS = {"vecrenum", "vecplace", "pdot", "pstack", "getpktf"}
# port helpers: KERNAL/char ROM on/off become RAM helpers or disappear in layout H; never a far call
PORTH = ["kerromein", "kerromaus", "charen0", "charen1"]
# jsr basromein/basromaus -> "lda #$36 : nop": 3 bytes, 4 cycles. TSB code always runs with $36 in layout H, and
# Neo uses the port value these helpers leave in A (dispatch: sta portspei, restored later by prestor).
NOP3 = "lda #$36\t; u38: was jsr basromein/aus\n\tnop"
# BASIC ROM jump targets that never return to the jumper's caller (true exits): main loop, NEWSTT, GONE,
# READY, error output, LIST loop, warm start; $B2EA takes arguments its caller pushed (PLACE on arrays)
NONRET = {0xA474, 0xA7AE, 0xA7E7, 0xA483, 0xA486, 0xA43A, 0xA447, 0xAF08, 0xE386, 0xE37B, 0xA6F6, 0xA71A, 0xB2EA,
          0xA437, 0xE0F9}
# BASIC routines that reset the stack (CLR keeps one return address, SP = $FA): RCS thunk
SPRESET = {0xA655, 0xA659, 0xA660, 0xE422}
# KERNAL entries that go through TSB's LOAD/SAVE vectors: called in BASIC state (RC)
KVEC = {0xFFD5, 0xFFD8}      # NOP abs ($0C): 3 bytes, 4 cycles, no flags, reads $EAEA (RAM)


def is_basic(t):
    return 0xA000 <= t < 0xC000 or 0xE000 <= t < 0xE4D3


ROW = re.compile(r"^\s*(\d+)\s+([0-9a-f]{4})\s+([0-9a-f]+)(\.\.\.)?\s*(.*)$")


def rows_all(rep):
    """Report rows: list of (file, line, addr, bytes (maybe truncated), src); and labels {name: addr}."""
    out, cur, labels = [], None, {}
    for raw in open(rep, encoding="latin-1"):
        m = re.match(r"^; \*+ Source: (.*)$", raw.strip())
        if m: cur = m.group(1); continue
        m = ROW.match(raw.rstrip("\n"))
        if not m: continue
        src = m.group(5)
        lab = re.match(r"^([A-Za-z_][\w.]*)", src)
        if lab and lab.group(1) not in neoinventory.OPS_MN: labels.setdefault(lab.group(1), int(m.group(2), 16))
        out.append((cur, int(m.group(1)), int(m.group(2), 16), bytes.fromhex(m.group(3)), src))
    return out, labels


def rows_main(rep):
    rows, _ = rows_all(rep)
    return [r[1:] for r in rows if r[0] == "tsbneo.a"]


def decode(rows, labels, equ=()):
    """Instructions of the main file: dicts like neoinventory's, plus 'kind' of the operand."""
    ins = []
    for lno, addr, hexb, src in rows:
        code = src.split(";")[0]
        lab = re.match(r"^([A-Za-z_][\w.]*)", code)
        stmt = code[lab.end():] if lab and lab.group(1) not in neoinventory.OPS_MN else code
        stmt = re.sub(r"^\s*[+-]*\s*", "", stmt).strip()
        mm = re.match(r"^([a-z]{3})\b\s*(.*)$", stmt)
        if not mm or not hexb or hexb[0] not in neoinventory.OPS: continue
        mn, mode = neoinventory.OPS[hexb[0]]
        if mn != mm.group(1) or len(hexb) != neoinventory.MODES[mode]: continue
        opnd = mm.group(2).strip()
        val = hexb[1] | (hexb[2] << 8) if len(hexb) == 3 else (hexb[1] if len(hexb) == 2 else None)
        t = re.match(r"^\(?\s*([$%]?[\w.]+)", opnd)
        if re.match(r"^[+-]+$", opnd): kind = "label"
        elif not t: kind = "expr"
        elif t.group(1).startswith("$") or t.group(1).isdigit(): kind = "literal"
        elif t.group(1) in equ: kind = "equate"
        elif t.group(1) in labels: kind = "label"
        else: kind = "equate"
        ins.append(dict(line=lno, addr=addr, mn=mn, mode=mode, val=val, opnd=opnd, kind=kind, src=src, len=len(hexb)))
    return ins


def closure(ins, start_addrs, region=None):
    """Addresses reachable from start_addrs inside the same region (fall-through, branches, jsr/jmp)."""
    region = region or neoinventory.region
    by = {i["addr"]: k for k, i in enumerate(ins)}
    seen, todo = set(), list(start_addrs)
    while todo:
        a = todo.pop()
        reg = region(a)
        while a in by and a not in seen and region(a) == reg:
            seen.add(a); i = ins[by[a]]
            if i["mode"] == "rel":
                off = i["val"] - 256 if i["val"] >= 128 else i["val"]
                todo.append(a + 2 + off)
            if i["mn"] in ("jsr", "jmp") and i["mode"] == "abs" and i["kind"] == "label" \
                    and region(i["val"]) == reg:
                todo.append(i["val"])
            if i["mn"] in ("rts", "rti") or (i["mn"] == "jmp"): break
            nk = by[a] + 1
            if nk >= len(ins): break
            a = ins[nk]["addr"]
    return seen


class Gen:
    region = staticmethod(neoinventory.region)
    bank = BANK
    flash = False

    def __init__(self):
        self.rep = neoprofile.report()
        self.equ, labs, _ = neoinventory.parse(self.rep)
        lbl = self.rep[:-4] + ".lbl"
        if not os.path.exists(lbl) or os.path.getmtime(lbl) < os.path.getmtime(SRC):
            import subprocess
            subprocess.check_call([os.environ.get("ACME", "acme"), "-f", "plain", "-o", self.rep[:-4] + ".bin", "-l", lbl,
                                   "tsbneo.a"], cwd=os.path.join(ROOT, "TSBneo"))
        self.labels = {}
        for ln in open(lbl):
            m = re.match(r"\s*([A-Za-z_][\w.]*)\s*=\s*\$([0-9a-fA-F]+)", ln)
            if m: self.labels[m.group(1)] = int(m.group(2), 16)
        self.rows = rows_main(self.rep)
        self.ins = decode(self.rows, self.labels, self.equ)
        self.addr2label = {}
        for n, a in self.labels.items(): self.addr2label.setdefault(a, n)
        self.hot = closure(self.ins, region=self.region, start_addrs=[self.labels[h] for h in HOT + PORTH])
        # plus every helper that is called across regions and is at most COPY_MAX bytes with everything it reaches
        # in its own region (B2.1 finding: DO's search calls inc20 once per program byte)
        by = {i["addr"]: i for i in self.ins}
        for t in {i["val"] for i in self.ins if i["mn"] in ("jsr", "jmp") and i["mode"] == "abs"
                  and i["kind"] == "label" and self.region(i["addr"]) != self.region(i["val"])
                  and "other" not in (self.region(i["addr"]), self.region(i["val"]))}:
            c = closure(self.ins, region=self.region, start_addrs=[t])
            if sum(by[a]["len"] for a in c if a in by) <= COPY_MAX: self.hot |= c
        self.lines = open(SRC, encoding="latin-1").read().split("\n")
        self.edits = {}          # line number -> new text
        self.rc, self.rx, self.fc, self.fj = {}, {}, {}, {}   # name -> target / (target, bank)
        self.rt, self.rcs, self.ft, self.mixed = {}, {}, {}, set()
        self.notes = collections.Counter()

    def name_of(self, a):
        return self.addr2label.get(a) or "L%04x" % a

    # --- line editing (size-preserving) ---------------------------------------------------------------
    def sub_operand(self, line, old_mn, new_text):
        s = self.edits.get(line, self.lines[line - 1])
        code, sep, com = s.partition(";")
        m = re.search(r"\b%s\b\s*[^\s;]+" % old_mn, code)
        assert m, (line, s)
        code = code[:m.start()] + new_text + code[m.end():]
        self.edits[line] = code + sep + com

    def classify(self):
        """Edits for the B2.1/B2.2 transformation."""
        L = self.labels
        sprtab = L["sprtab"]
        for i in self.ins:
            reg = self.region(i["addr"])
            if reg == "other": continue
            if i["mn"] in ("jsr", "jmp") and i["mode"] == "abs":
                t = i["val"]
                if i["kind"] in ("literal", "equate") and (is_basic(t) or t == 0x7400 or t in KVEC):
                    if t in SPRESET:
                        n = "rcs_%04x" % t; self.rcs[n] = t; self.notes["stack-resetting BASIC routine -> RCS"] += 1
                    elif i["mn"] == "jsr":
                        n = "rc_%04x" % t; self.rc[n] = t; self.notes["rom jsr -> RC"] += 1
                    elif t in NONRET or self.labels["sgetari"] <= i["addr"] < self.labels["sgetari"] + 0x20:
                        # (sgetari's V2 exits: the IEVAL handler itself, entered from EVAL; no ev_ret frame there)
                        n = "rx_%04x" % t; self.rx[n] = t; self.notes["rom jmp (no return) -> RX"] += 1
                    else:
                        self.rc["rc_%04x" % t] = t
                        n = "rt_%04x" % t; self.rt[n] = t; self.notes["rom jmp (tail call) -> RT"] += 1
                    self.sub_operand(i["line"], i["mn"], "%s %s" % (i["mn"], n))
                elif i["kind"] in ("literal", "equate") and t in (0xF4A5, 0xF5ED) and \
                        self.labels["sysload"] <= i["addr"] <= self.labels["syssave"] + 8:
                    n = "rx_%04x" % t; self.rx[n] = t; self.notes["LOAD/SAVE vector handler exit -> RX"] += 1
                    self.sub_operand(i["line"], i["mn"], "%s %s" % (i["mn"], n))
                elif i["kind"] == "label" and i["opnd"] in ("basromein", "basromaus"):
                    if i["mn"] == "jsr":
                        self.set_insn(i, NOP3); self.notes["jsr basromein/aus removed"] += 1
                    else:
                        self.set_insn(i, "lda #$36\n\trts"); self.notes["jmp basromein/aus -> rts"] += 1
                elif i["kind"] == "label" and self.region(t) not in (reg, "other") \
                        and (t not in self.hot or (self.flash and self.bank.get(reg) is None)) \
                        and self.bank.get(self.region(t)) is not None:
                    tb = self.bank[self.region(t)]
                    nm = self.name_of(t)
                    if i["mn"] == "jsr":
                        n = "fc_%s" % nm; self.fc[n] = (t, tb, self.bank.get(reg)); self.notes["cross jsr -> FC"] += 1
                    elif self.flash and self.returns(t) == {"rts"}:
                        # tail call into a routine that returns: far call + rts (a far jump would return in the
                        # wrong bank)
                        self.fc["fc_%s" % nm] = (t, tb, self.bank.get(reg))
                        n = "ft_%s" % nm; self.ft[n] = (t, tb); self.notes["cross jmp to a returning routine -> FT"] += 1
                    else:
                        n = "fj_%s" % nm; self.fj[n] = (t, tb); self.notes["cross jmp -> FJ"] += 1
                        if self.flash and "rts" in self.returns(t) and nm not in EXIT_ONLY: self.mixed.add(nm)
                    self.sub_operand(i["line"], i["mn"], "%s %s" % (i["mn"], n))
                elif i["kind"] == "label" and self.region(t) not in (reg, "other"):
                    self.notes["cross call to a hot helper (stays in bank)"] += 1
            if i["mn"] == "jmp" and i["mode"] == "ind" and i["val"] == 0xA002:
                self.rx["rx_e37b"] = 0xE37B
                self.set_insn(i, "jmp rx_e37b"); self.notes["jmp ($a002) -> RX $e37b"] += 1
            if i["mn"] == "jsr" and i["val"] == 0x54:   # pspeibe: ROM call through $54
                self.set_insn(i, "jsr rc_help"); self.notes["pspeibe jsr $54 -> RC"] += 1
            if i["mn"] == "lda" and i["mode"] == "abx" and i["val"] in (0xA326, 0xA327):
                self.set_insn(i, "jsr romrd_%04x" % i["val"]); self.notes["ROM table read -> helper"] += 1
        # tsberrs prints a message whose text may be in the BASIC ROM ($22/$23 from the $A326 table): ROM read helper
        t = [i for i in self.ins if i["addr"] == L["tsberrs"]][0]
        assert t["src"].startswith("tsberrs\tldy #0")
        self.set_insn(t, "jmp tsberrs_u38\n\t!byte $ea")
        self.set_insn([i for i in self.ins if i["addr"] == L["tsberrs"] + 2][0], "")
        self.notes["tsberrs (ROM message text) -> helper"] += 1
        # IEVAL: the TSB-function paths of sgetari end with rts; they get the ev_ret frame (the V2 path must not)
        sg = [i for i in self.ins if L["sgetari"] <= i["addr"] < L["sgetari"] + 0x40]
        j = [i for i in sg if i["mn"] == "jmp" and i["opnd"] == "csgetari1"][0]
        self.set_insn(j, "jmp ev_csg"); self.notes["IEVAL TSB path: ev_ret frame"] += 1
        for lab in ("gethex", "getbin"):
            d = [i for i in self.ins if L[lab] <= i["addr"] < L[lab] + 8 and i["opnd"] == "getdouble"][0]
            self.set_insn(d, "jsr ev_getdbl"); self.notes["IEVAL TSB path: ev_ret frame"] += 1
        # KERNAL-off spans (hi-res pixels): kerromaus disappears, the bitmap accesses go through the $DFxx helpers
        for i in self.ins:
            if i["mn"] == "jsr" and i["opnd"] == "kerromaus":
                self.set_insn(i, NOP3.replace("basromein/aus", "kerromaus")); self.notes["jsr kerromaus removed"] += 1
        for lab, op, tab in (("hset", "ora", "gbittabs"), ("herase", "and", "gbittabl"), ("hinvert", "eor", "gbittabs")):
            a = L[lab]; blk = [i for i in self.ins if a <= i["addr"] < a + 7]
            assert [i["mn"] for i in blk] == ["lda", op, "sta"] and blk[1]["opnd"] == tab + ",x", blk
            self.set_insn(blk[0], "lda %s,x\n\tjmp h_%s\n\tnop" % (tab, op))
            self.set_insn(blk[1], ""); self.set_insn(blk[2], "")
            self.notes["pixel read-modify-write -> KERNAL-off helper"] += 1
        for lab in ("testdot", "tdot0"):
            a = L[lab]; blk = [i for i in self.ins if a <= i["addr"] < a + 5]
            assert [i["mn"] for i in blk] == ["lda", "and"] and blk[1]["opnd"] == "gbittabs,x", blk
            self.set_insn(blk[0], "jsr h_tst\n\tnop\n\tnop"); self.set_insn(blk[1], "")
            self.notes["pixel test -> KERNAL-off helper"] += 1
        # CHAR: the char ROM is switched in only around each read (I/O, hence the $DFxx stubs, stay visible for PLOT)
        cz = L["charzei"]
        c0 = [i for i in self.ins if cz <= i["addr"] < cz + 8 and i["mn"] == "jsr" and i["opnd"] == "charen0"][0]
        self.set_insn(c0, NOP3.replace("basromein/aus", "charen0"))
        rd = [i for i in self.ins if cz < i["addr"] < cz + 0x80 and i["mn"] == "lda" and i["opnd"] == "($fe),y"][0]
        nx = [i for i in self.ins if i["addr"] == rd["addr"] + 2][0]
        assert nx["mn"] == "and" and nx["opnd"] == "$ac"
        self.set_insn(rd, "jsr h_chrand\n\tnop"); self.set_insn(nx, "")
        self.notes["CHAR: char ROM read -> helper"] += 1
        # basromein/basromaus themselves stay: Neo's overlays (TSB.MEM, TSB.EXT, TSB.HSG) call them at fixed addresses
        # the IRQ handler returns to c_irq instead of the KERNAL
        sirq_end = [i for i in self.ins if i["mn"] == "jmp" and i["val"] == 0xEA31]
        assert len(sirq_end) == 1
        self.set_insn(sirq_end[0], "rts\n\t!byte $ea,$ea")
        # vectors
        self.edit_text(L["tsbvecs"], "!wo warmstart,sloop,tokenize,slist,sbasbef,sgetari",
                       "!wo u_ierror,u_imain,u_icrnch,u_iqplop,u_igone,u_ieval")
        self.edit_text(L["loadsave"], "!wo sysload,syssave", "!wo u_load,u_save")
        for i in self.ins:
            if i["opnd"] in ("#>sirq", "#<sirq"):
                self.set_insn(i, "lda %s" % i["opnd"].replace("sirq", "u_irq"))
        # NMI/BRK vectors in COLD: replace the block from "ldx #>ssnmi" to "sta nmivec" (28 bytes)
        a = [i for i in self.ins if i["opnd"] == "#>ssnmi"][0]
        b = [i for i in self.ins if i["mn"] == "sta" and i["opnd"] == "nmivec"][0]
        blk = [i for i in self.ins if a["addr"] <= i["addr"] <= b["addr"]]
        size = sum(i["len"] for i in blk)
        self.set_insn(blk[0], "jsr u38_setvec\n\tjmp +\n\t!fill %d,$ea\n+" % (size - 6))
        for i in blk[1:]: self.set_insn(i, "")
        self.notes["COLD vector block -> u38_setvec"] += 1
        # command dispatch table: entries in another region than the dispatcher (core)
        disp_reg = self.region(L["sprtab"])
        for lno in range(self.line_of(sprtab), len(self.lines) + 1):
            s = self.lines[lno - 1]
            m = re.match(r"^(\w*\s*!wo\s+)(\w+)-1(.*)$", s)
            if not m:
                if re.match(r"^\s*(!if\b|\}|!byte|!by\b)", s) and not s.strip().startswith("!by 0"): continue
                if lno > self.line_of(sprtab) and not s.strip().startswith(";") and s.strip(): break
                continue
            if m.group(2) not in L: continue      # (the cartridge=1 branch of an !if)
            t = L[m.group(2)]
            if self.region(t) != disp_reg and (self.flash or t not in self.hot) and self.bank.get(self.region(t)) is not None:
                n = "fj_" + m.group(2); self.fj[n] = (t, self.bank[self.region(t)])
                self.edits[lno] = m.group(1) + n + "-1" + m.group(3); self.notes["dispatch table -> FJ"] += 1
        # code that restores dispatch entries (RENUM/PLACE after MEM) must store the same values
        for i in self.ins:
            m = re.match(r"^#([<>])(\w+)-1$", i["opnd"])
            if m and ("fj_" + m.group(2)) in self.fj:
                self.set_insn(i, "%s #%sfj_%s-1" % (i["mn"], m.group(1), m.group(2)))
        bad = [i for i in self.ins if re.match(r"^#[<>]\w+$", i["opnd"]) and i["opnd"][2:] in ("befplace",)]
        for i in bad:   # "lda #>befplace" (sic, no -1) next to "#<befplace-1": same high byte in Neo
            if "fj_befplace" in self.fj: self.set_insn(i, "%s #>fj_befplace-1" % i["mn"])

    def returns(self, x):
        """Outcomes of a JMP to x, at the jumper's stack depth: 'rts' (returns to the jumper's caller), 'exit' (BASIC
        ROM exit, error, interpreter loop), 'unknown'. JSRs are assumed to return."""
        if not hasattr(self, "_ret"): self._ret = {}
        if x in self._ret: return self._ret[x]
        by = {i["addr"]: k for k, i in enumerate(self.ins)}
        seen, todo, out = set(), [x], set()
        while todo:
            a = todo.pop()
            while a not in seen:
                seen.add(a)
                if a not in by: out.add("unknown"); break
                i = self.ins[by[a]]
                if i["mode"] == "rel":
                    off = i["val"] - 256 if i["val"] >= 128 else i["val"]; todo.append(a + 2 + off)
                if i["mn"] == "rts": out.add("rts"); break
                if i["mn"] == "rti": out.add("exit"); break
                if i["mn"] == "jmp":
                    t = i["val"]
                    if i["mode"] == "ind": out.add("exit" if t in (0x300, 0x308, 0xA002) else "unknown")
                    elif i["kind"] == "label" and 0x8000 <= t < 0xD000: todo.append(t)
                    elif t in NONRET: out.add("exit")
                    elif 0xA000 <= t < 0xC000 or t >= 0xE000: out.add("rts")
                    else: out.add("unknown")
                    break
                k = by[a] + 1
                if k >= len(self.ins): break
                a = self.ins[k]["addr"]
        self._ret[x] = out
        return out

    def set_insn(self, i, text):
        s = self.lines[i["line"] - 1]
        code, sep, com = s.partition(";")
        m = re.match(r"^([A-Za-z_][\w.]*|[+-]+)?(\s*)", code)
        lab = m.group(1) or ""
        self.edits[i["line"]] = (lab + "\t" + text).rstrip() + ("\t;" + com if com else "")

    def edit_text(self, addr, old, new):
        ln = self.line_of(addr)
        assert old in self.lines[ln - 1], (old, self.lines[ln - 1])
        self.edits[ln] = self.lines[ln - 1].replace(old, new)

    def line_of(self, addr):
        return [i for i in self.ins if i["addr"] == addr][0]["line"] if any(i["addr"] == addr for i in self.ins) \
            else [r[0] for r in self.rows if r[1] == addr][0]

    def irq_check(self):
        """The IRQ handler (sirq and what it reaches) must make no stub call: interrupts do not save t_a/t_p/jv."""
        reach = closure(self.ins, region=self.region, start_addrs=[self.labels["sirq"]])
        bad = [i for i in self.ins if i["addr"] in reach and i["line"] in self.edits
               and re.search(r"\b(rc_|rx_|fc_|fj_|rt_|rcs_)", self.edits[i["line"]])]
        return reach, bad

    # --- output ---------------------------------------------------------------------------------------
    def source(self):
        return "\n".join(self.edits.get(n + 1, l) for n, l in enumerate(self.lines))

    def thunks(self, bank_of_site=None):
        out = []
        for n, t in sorted(self.rc.items()):
            out.append("%s\t+RC $%04x, RC_BANK" % (n, t))
        for n, t in sorted(self.rx.items()):
            out.append("%s\t+RX $%04x" % (n, t))
        for n, t in sorted(self.rt.items()):
            out.append("%s\t+RT rc_%04x" % (n, t))
        for n, t in sorted(self.rcs.items()):
            out.append("%s\t+RCS $%04x, RC_BANK" % (n, t))
        for n, (t, tb, b) in sorted(self.fc.items()):
            out.append("%s\t+FC $%04x, %d, RC_BANK" % (n, t, tb))
        for n, (t, tb) in sorted(self.fj.items()):
            out.append("%s\t+FJ $%04x, %d" % (n, t, tb))
        return "\n".join(out) + "\n"


B21_TOP = r"""; generated by tools/u38gen.py b21 -- B2.1 speed spike image ($6000-$CFFF)
	!cpu 6510
	EF_ON		= $04		; spike: cartridge stays off (TSB Neo in RAM); same cycles as $07
	BANK_CORE	= 1
	RC_BANK		= 1		; spike: one copy of every thunk
	U38_IGONE_BANK = 1
	U38_IEVAL_BANK = 1
	U38_IERROR_BANK = 1
	U38_IMAIN_BANK = 1
	U38_ICRNCH_BANK = 1
	U38_IQPLOP_BANK = 1
	U38_BRK_BANK = 1
	U38_LOAD_BANK = 1
	U38_SAVE_BANK = 1
	U38_IRQ_BANK = 1
	U38_NMI_BANK = 1

	U38_IGONE	= sbasbef
!ifdef U38_FASTEVAL {
	U38_IEVAL	= sgetari + 7	; after "lda #0 : sta $0d : jsr chrget" (done by f_ieval in RAM)
} else {
	U38_IEVAL	= sgetari
}
	U38_IERROR	= warmstart
	U38_IMAIN	= sloop
	U38_ICRNCH	= tokenize
	U38_IQPLOP	= slist
	U38_BRK		= sbrk
	U38_LOAD	= sysload
	U38_SAVE	= syssave
	U38_IRQ		= sirq
	U38_NMI		= snmi
	!src "core38.a"
	!src "tsbneo.a"

	* = $6000
u38_area
	+U38_COMMON
; COLD's vector block (replaces 28 bytes in befcold): NMI/BRK to the entry stubs, JiffyDOS keys off
u38_setvec
	ldx #>ssnmi
	stx $fffa+1		; RAM NMI vector (KERNAL off): TSB Neo's own handler, it runs in RAM here
	stx $9b			; JiffyDOS keys off (TSB Neo writes $80)
	lda #<ssnmi
	sta $fffa
	lda #<u_nmi
	sta nmivec
	lda #>u_nmi
	sta nmivec+1
!ifdef U38_FASTEVAL {
	lda #<f_ieval		; IEVAL vector: RAM fast path
	sta $030a
	lda #>f_ieval
	sta $030b
}
	lda #<u_brk
	sta brkvec
	lda #>u_brk
	sta brkvec+1
	rts
; ROM call of TSB Neo's helper pspeibe: target already in $55/$56
rc_help	sta t_a
	lda #RC_BANK
	pha
	lda help+1
	sta jv+1
	lda help+2
	sta jv+2
	jmp rc_stub
; reads of the BASIC ROM's error-address table (OUT, error messages): cold
romrd_a326
	lda #ST_BASIC
	sta CPU_PORT
	lda $a326,x
romrd_back
	pha
	lda #ST_TSB
	sta CPU_PORT
	pla
	rts
romrd_a327
	lda #ST_BASIC
	sta CPU_PORT
	lda $a327,x
	jmp romrd_back
; IEVAL handler, TSB function paths: the ev_ret frame under the handler's return
ev_csg	+EV_JMP csgetari1
ev_getdbl
	+EV_PUSH getdouble
; hi-res pixels: operation (opcode of ora/and/eor #imm) into the $DFxx helper, mask in A
h_ora	pha
	lda #$09
	sta k_op
	pla
	jmp k_rmw
h_and	pha
	lda #$29
	sta k_op
	pla
	jmp k_rmw
h_eor	pha
	lda #$49
	sta k_op
	pla
	jmp k_rmw
h_chrand
	php
	sei			; I/O (and with it $0314's stub) is off while the char ROM is in
	lda CPU_PORT
	and #$fb
	sta CPU_PORT
	lda ($fe),y
	pha
	lda CPU_PORT
	ora #$04
	sta CPU_PORT
	pla
	plp
	and $ac
	rts
h_tst	jsr k_rd
	and gbittabs,x
	rts
; message text output (TSB's tsberrs): text in the BASIC ROM is read in BASIC state
tsberrs_u38
	ldy #0
	sty $13
-	jsr romrd_22
	php
	and #$7f
	jsr bsout
	iny
	plp
	bpl -
	rts
romrd_22
	lda $23
	cmp #$a0
	bcc +
	cmp #$c0
	bcs +
	lda #ST_BASIC
	sta CPU_PORT
	lda ($22),y
	jmp romrd_back
+	lda ($22),y
	rts
!ifdef U38_FASTEVAL {
; option O1: IEVAL fast path in RAM (BASIC state): V2 operands never enter flash
f_ieval	lda #0
	sta $0d
	jsr $0073
	bcs +
	jmp $bcf3
+	cmp #$24
	beq ++
	cmp #$25
	beq ++
	cmp #$64
	beq ++
	jmp $ae92
++	jmp u_ieval		; "$", "%", TSB function: into sgetari after its CHRGET (A, C kept)
}
u38_install
	+U38_INSTALL
	rts
	!src "thunks.a"
	+U38_DF_IMAGE
	+U38_FF_IMAGE
u38_area_end
!if u38_area_end > $8000 { !error "B2.1 spike: thunk area overflows into $8000" }
"""


# ----------------------------------------------------------------------------------------------------------------
# Flash build (B2.2 spike, B3 TSB Ultra): TSB Neo's code from flash. Neo's code is split at routine boundaries into
# parts, each assembled at $A000 in its own ROMH bank (labels via !pseudopc). Part S (SCRSV/SCRLD: self-modifying,
# KERNAL and I/O off) runs from RAM at U38_C7_AT. Part R ($C000-$CFFF) is TSB Neo's data, copied to RAM at its
# addresses; the code Neo had there ($C750-$C9CE, $CC00-$CFFA) is in flash, which frees $C750-$C9CE for RAM helpers
# (decision 3, 29 Nov). Crossings between parts go through the stubs; calls into RAM parts are plain. Each bank: part
# code from $A000, then its thunks, helper copies and table copies ("extras"), then the common block at COMMON_AT.
# ----------------------------------------------------------------------------------------------------------------
PARTS = [("R", 0xC000, 0xD000, None)]      # flash parts are added by split_parts()
SPLIT = [(0x8000, 0xA00E, 3), (0xA00E, 0xA539, 1), (0xA67E, 0xC000, 3), (0xC750, 0xC9CF, 1), (0xCC00, 0xCFFB, 1)]
# ($A000-$A00D belongs to the routine that starts at $9FF4 and runs across Neo's region boundary)
# SCRSV/SCRLD ($A539-$A67D): only its byte loops run from RAM (part S: ss1-ss5, distr, bloop with port $34); its
# parameter code (chkstate..befscrsv's header, RESTORE, intro, DEF, chkfchlen, scrrest) is flash, as more ranges of
# the part before it (B4 decision 2). A part may have several address ranges: they are assembled one after the other
# at the part's place (!pseudopc chained), so branches between them stay in the part.
S_RAM = [("ss1", "scrsvrst"), ("distr", "distr+3"), ("bloop", "chkfchlen")]
S_FLASH = [("chkstate", "ss1"), ("scrsvrst", "distr"), ("distr+3", "bloop"), ("chkfchlen", "befmmob")]
U38_C7_AT, U38_C7_END = 0xC750, 0xC9CF


def split_parts(ins, labels):
    """Split points at routine boundaries: a labelled instruction right after an unconditional rts/rti/jmp, with no
    branch across it, closest to equal sizes."""
    global PARTS
    by = sorted(ins, key=lambda i: i["addr"])
    lab = set(labels.values())
    branches = []
    for i in by:
        if i["mode"] == "rel":
            off = i["val"] - 256 if i["val"] >= 128 else i["val"]; branches.append((i["addr"], i["addr"] + 2 + off))
    cands = []
    for p_, i in zip(by, by[1:]):
        if p_["addr"] + p_["len"] == i["addr"] and i["addr"] in lab and (p_["mn"] in ("rts", "rti") or
                                                                        (p_["mn"] == "jmp")):
            a = i["addr"]
            if not any(min(x, y) < a <= max(x, y) for x, y in branches): cands.append(a)
    parts, names, bank = [], iter("ABCDEFGHIJKLMN"), 1
    for s0, e0, n in SPLIT:
        cuts = [s0]
        for k in range(1, n):
            ideal = s0 + (e0 - s0) * k // n
            cuts.append(min((c for c in cands if cuts[-1] < c < e0), key=lambda c: abs(c - ideal)))
        cuts.append(e0)
        for a, b in zip(cuts, cuts[1:]):
            parts.append((next(names), a, b, bank)); bank += 1

    def ad(x):
        n, _, off = x.partition("+")
        return labels[n] + int(off or 0)
    s_lo = ad(S_FLASH[0][0])
    pk, pb = [(k, b) for k, a, e, b in parts if e == s_lo][0]       # the part that ends where SCRSV's code starts
    parts += [(pk, ad(a), ad(e), pb) for a, e in S_FLASH]
    PARTS = sorted(parts, key=lambda p: p[1]) + [("S", ad(a), ad(e), None) for a, e in S_RAM] + \
        [("R", 0xC000, 0xD000, None)]
    return PARTS


def part_ranges(k):
    """The address ranges of part k, in address order (index n = range number)."""
    return sorted([(s, e) for k_, s, e, b in PARTS if k_ == k])


def part_keys():
    """Part names in order of first appearance, with their bank (None: RAM)."""
    seen = {}
    for k, s, e, b in PARTS: seen.setdefault(k, b)
    return list(seen.items())


COMMON_AT = 0xB800
# Fafa, 30 Nov: the Neo-only check (RUN/LOAD rules, warning, too-large rule, switch keeping the program) is "pending,
# future release": built only with U38_NEOCHECK=1 in the environment (OFF by default; b4.a's !ifdef U38_NEOCHECK)
NEOCHECK = os.environ.get("U38_NEOCHECK", "0") not in ("", "0")
U38_LAUNCH_BANK = 3      # ROML bank of the Ultra launcher (CBM80; additions/ultra38/u38_launcher.a)
U38_B4_BANK = 8          # phase B4's code (additions/ultra38/b4.a) goes into this bank (bank 1 is nearly full)
# RAM helpers in Neo's unused gap $C3E8-$C3FF (24 bytes): BASIC-ROM reads and newopen (called in BASIC state)
GAP_HELPERS = """rd_a326	lda $a326,x
	rts
rd_a327	lda $a327,x
	rts
rd_22	lda ($22),y
	rts
newopen_ram
	jsr $e219		; (TSB Neo's newopen, run in BASIC state from the ROM-call table)
	lda drive
	sta $ba
	jmp $e1c1
"""


def part_of(a):
    for k, s, e, b in PARTS:
        if s <= a < e: return k
    return "other"


WRITES_MN = {"sta", "stx", "sty", "inc", "dec", "asl", "lsr", "rol", "ror"}


class FlashGen(Gen):
    region = staticmethod(part_of)
    bank = {k: b for k, s, e, b in PARTS if b}
    flash = True

    def __init__(self):
        Gen.__init__(self)
        split_parts(self.ins, self.labels)
        FlashGen.bank = {k: b for k, s, e, b in PARTS if b}
        self.bank = FlashGen.bank
        # helpers copied into every bank that calls them (B2.1 finding): B1's hot list and every helper of at most
        # COPY_MAX bytes with what it reaches in its own part; never code with self-modified or RAM-only parts
        by = {i["addr"]: i for i in self.ins}
        self.hot, self.hotroots = set(), {}
        roots = set(self.labels[h] for h in HOT + FORCE_COPY)
        for i in self.ins:
            if i["mn"] in ("jsr", "jmp") and i["mode"] == "abs" and i["kind"] == "label" \
                    and part_of(i["addr"]) != part_of(i["val"]) and part_of(i["val"]) in self.bank:
                roots.add(i["val"])
        for t in sorted(roots):
            if part_of(t) not in self.bank: continue
            c = closure(self.ins, region=part_of, start_addrs=[t])
            size = sum(by[a]["len"] for a in c if a in by)
            if t in [self.labels[h] for h in FORCE_COPY]:
                assert size <= 200, ("forced copy too large", self.name_of(t), size)
                self.hotroots[t] = c; self.hot |= c
            elif (t in [self.labels[h] for h in HOT] and size <= 160 and not os.environ.get("U38_NOHOT")) or size <= COPY_MAX:
                self.hotroots[t] = c; self.hot |= c
        self.lnum = {i["addr"]: i["line"] for i in self.ins}
        self.byaddr = {i["addr"]: i for i in self.ins}
        self.extra_labels = set()
        self.mixed_ok = {}

    # ---------------------------------------------------------------------------------------------------------------
    def build(self, out):
        self.classify()
        L = self.labels
        lines = [self.edits.get(i + 1, l) for i, l in enumerate(self.lines)]   # one element per original line
        lpart = {}
        for lno, a, hb, src in self.rows: lpart.setdefault(lno, part_of(a))
        cur = "A"
        for n in range(len(self.lines)):
            cur = lpart.get(n + 1, cur); lpart[n + 1] = cur
        self.lpart = lpart

        def ln_of(label):
            return self.line_of(L[label])

        def setline(label, old_re, new, count=1):
            n = ln_of(label) - 1
            new_s, k = re.subn(old_re, new, lines[n], count=count)
            assert k, (label, old_re, lines[n]); lines[n] = new_s

        # --- self-modifying code and code-area variables (flash cannot be written) -----------------------------
        # USE: the branch at toul3 gets one of three offsets ($2C assembled, $25 and $F7 written): a RAM byte
        a_t = L["toul3"]
        self.toul3 = {}
        neo0 = open(self.rep[:-4] + ".bin", "rb").read()
        for off in (0x2C, 0x25, 0xF7):
            t = a_t + 2 + (off - 256 if off >= 128 else off)
            if t in self.byaddr: self.toul3[off] = "jmp " + self.need_label(t)
            else:   # TSB Neo lands inside an instruction: the bytes from there up to the next instruction, then on
                nxt = min(a for a in self.byaddr if a > t)
                self.toul3[off] = "!byte %s\t; (TSB Neo branches into an operand here)\n\tjmp %s" % (
                    ",".join("$%02x" % b for b in neo0[t - 0x8000:nxt - 0x8000]), self.need_label(nxt))
        setline("toul3", r"beq use5", "bne +\n\tjmp u38_toul3go\n+")
        for i in self.ins:
            if i["mn"] == "sta" and i["opnd"] == "toul3+1": lines[i["line"] - 1] = lines[i["line"] - 1].replace(
                "sta toul3+1", "sta u38_toul3")
            if i["mn"] == "sta" and i["opnd"] == "getpktf": lines[i["line"] - 1] = lines[i["line"] - 1].replace(
                "sta getpktf", "sta u38_getpktf")
        # MOB: getpktf's first byte toggled between JSR ($20) and RTS ($60): a RAM flag
        setline("getpktf", r"^getpktf\tjsr gnextpar",
                "getpktf\tphp\n\tbit u38_getpktf\t; u38: $60 = return at once (was a patched RTS)\n\tbvc +\n\tplp\n\trts\n"
                "+\tplp\n\tjsr gnextpar")
        # PAINT: pdot/pstack are variables in the code area
        for v in ("pdot", "pstack"):
            setline(v, r"^%s\b" % v, "%s_neo" % v)
        # MEM/NRM: the dispatch entries of RENUMBER and PLACE are written (bad mode after MEM, back after NRM): RAM
        for v, t in (("vecrenum", "befrenum"), ("vecplace", "befplace")):
            setline(v, r"^%s(\s+!wo\s+)\S+" % v, r"%s_neo\1rv_%s__A-1" % (v, t[3:]))
        # NRM: TSB.MEM is TSB Neo's own $CC00 code (RENUMBER, PLACE), which is in flash: nothing to load
        setline("patchan", r"jsr \w*loadext", "clc\t; u38: TSB.MEM is in flash (no load)")
        # outpos (PLACE) pushes the array indices and jumps to $B2EA, which pulls them and returns to outpos's caller:
        # a return frame into TSB state (bank, u38_rcback-1) goes under the indices; the jmp stays an exit (RX)
        op = [i for i in self.ins if i["addr"] == L["outpos"]][0]
        lines[op["line"] - 1] += ("\n\tlda core_bank\t; u38: return frame for $b2ea's rts\n\tpha\n"
                                  "\tlda #>(u38_rcback - 1)\n\tpha\n\tlda #<(u38_rcback - 1)\n\tpha")
        # TRACE prints keywords from V2's table in the BASIC ROM ($A09E, trace4) or TSB's (tabbef, tr3) through ($20),y
        # in trace7: reads with the pointer in $A0xx-$A1xx go to the ROM (u38_rd20)
        n_rd20 = 0
        for i in self.ins:
            if L["trace7"] <= i["addr"] < L["tr3"] and i["mn"] == "lda":
                t2 = re.sub(r"\blda\s+\(\$20\),\s*y", "jsr u38_rd20", lines[i["line"] - 1])
                if t2 != lines[i["line"] - 1]: lines[i["line"] - 1] = t2; n_rd20 += 1
        assert n_rd20 == 2, n_rd20
        # TSB.EXT (DOS Wedge, loaded by INST to $CC00) ends its NRM path with jsr basromein ($8e3a), jsr dec7a ($8e31)
        # and jmp $959f (allnrm after "beq nrm3"): INST patches those three in RAM (u38_extpatch, part of allnrm)
        bi = [i for i in self.ins if L["befinst"] <= i["addr"] < L["befinst"] + 16 and i["mn"] == "bcs"][0]
        lines[bi["line"] - 1] += "\n\tjsr u38_extpatch\t; u38: TSB.EXT's calls into TSB Neo"
        bn = [i for i in self.ins if L["allnrm"] <= i["addr"] < L["nrm3"] and i["mn"] == "beq"][1]
        lines[bn["line"] - 1] += "\nu38_nrmcont\t; u38: TSB.EXT's jmp $959f lands here (u38_nrmw)"
        # rtc2 (CENTER, RETRACE) prints ($22) with length $69 through $ab24; RETRACE's text (version) is in flash
        r2 = [i for i in self.ins if L["rtc2"] <= i["addr"] < L["rtc2"] + 12 and i["mn"] == "jsr" and i["val"] == 0xAB24][0]
        t2 = re.sub(r"\bjsr\s+(\$ab24|rc_ab24)\b", "jsr u38_strout", lines[r2["line"] - 1])
        assert t2 != lines[r2["line"] - 1], lines[r2["line"] - 1]
        lines[r2["line"] - 1] = t2
        # the KERNAL's IOINIT ($fda3, start-up and COLD) writes $37 to the port: TSB state again right after it
        # (otherwise the next IRQ takes the flash code for BASIC state and returns with the cartridge off)
        n_io = 0
        for i in self.ins:
            if i["mn"] == "jsr" and i["val"] == 0xFDA3 and self.region(i["addr"]) != "other":
                lines[i["line"] - 1] += "\n\tpha\t\t; u38: TSB state after IOINIT\n\tlda #ST_TSB\n\tsta CPU_PORT\n\tpla"; n_io += 1
        assert n_io == 2, n_io
        # the overlay names: loadext takes the high byte from names for all of them (one page, 21 bytes)
        nm = [k for k, l in enumerate(lines) if re.match(r"^names\b", l)]
        assert len(nm) == 1
        lines[nm[0]] = "!if >* != >(* + 20) { !align 255, 0 }\t; u38: TSB Neo's names stay in one page\n" + lines[nm[0]]
        # execbef: TSB Neo switches the BASIC ROM in and jumps through IGONE ($0308): Ultra leaves in BASIC state too
        # (a hooked IGONE, e.g. TSB.HSG's, runs in RAM and calls the BASIC ROM)
        eb_ = [i for i in self.ins if L["execbef"] <= i["addr"] < L["execbef"] + 8 and i["mn"] == "jmp"][0]
        lines[eb_["line"] - 1] = re.sub(r"jmp\s+\(\$0308\)", "jmp u38_igojmp", lines[eb_["line"] - 1])
        assert "u38_igojmp" in lines[eb_["line"] - 1]
        # Ultra's look after every reset (Fafa, 13 Dec): tsbcols (COLD, and sbrk = RUN/STOP+RESTORE and BRK) sets border
        # and background 6, text 15 instead of TSB Neo's 11/12/0; it still returns A = 0, which sbrk stores into
        # $d4, mobbew and gmemflag. sbrk then prints CHR$(14) (as TSB Neo, whose playflag value it also is), CHR$(8)
        # (C= + SHIFT locked; $e518 unlocked it) and CHR$(147) (colour RAM 15 everywhere, $e518 left 14).
        n_ = ln_of("tsbcols") - 1
        blk = [i for i in self.ins if L["tsbcols"] <= i["addr"] < L["tsbcols"] + 15]
        assert [i["mn"] for i in blk] == ["ldx", "stx", "dex", "stx", "lda", "sta", "rts"], blk
        lines[n_] = "tsbcols\tldx #6\t\t; u38: Ultra's look: background and border blue"
        lines[blk[2]["line"] - 1] = ""
        lines[blk[4]["line"] - 1] = "\tlda #15\t\t; u38: text light grey"
        lines[blk[5]["line"] - 1] += "\n\tlda #0\t\t; u38: value 0 needed in sbrk"
        bo = [i for i in self.ins if L["sbrk"] <= i["addr"] < L["rs232nmi"] and i["mn"] == "jsr" and i["opnd"] == "bsout"]
        assert len(bo) == 1
        lines[bo[0]["line"] - 1] += "\n\tlda #8\t\t; u38: C= + SHIFT locked\n\tjsr bsout\n\tlda #$93\n\tjsr bsout"
        # Ultra repairs itself (Fafa, 1 Jan 2027): sloop (IMAIN) no longer sets $0314 whatever it holds, but calls
        # u38_vecrdy (bank 8, b4.a) once the text screen is back: KERNAL vectors at their ROM defaults are
        # reinstalled, a program's own handler stays. RUN/STOP+RESTORE and BRK (sbrk) set $0314 themselves, so they
        # still get rid of any handler, as in TSB Neo (there through sloop) and on a stock C64.
        blk = [i for i in self.ins if L["sloop"] <= i["addr"] < L["auto"]]
        assert [i["mn"] for i in blk[:5]] == ["sei", "lda", "sta", "lda", "sta"] and blk[4]["val"] == 0x0314, blk[:5]
        irqset = "\n".join("\t" + lines[i["line"] - 1].split(";")[0].strip() for i in blk[1:5])
        for i in blk[1:5]: lines[i["line"] - 1] = ""
        af = [i for i in blk if i["opnd"] == "autoflag"]
        assert len(af) == 1 and af[0]["mn"] == "lda"
        lines[af[0]["line"] - 1] = "\tjsr u38_vecrdy__A\t; u38: KERNAL vectors back after RESTOR\n" + lines[af[0]["line"] - 1]
        n_ = ln_of("sbrk") - 1
        assert re.match(r"^sbrk\tlda #\$04", lines[n_]), lines[n_]
        lines[n_] = "sbrk" + irqset + "\t; u38: (TSB Neo: in sloop)\n" + lines[n_][4:]
        # GRAPHICS: TSB.HSG as on the TSB Neo disk chains to TSB Neo at $80eb and $9567: patched in RAM after loading
        bg = [i for i in self.ins if L["befgraphics"] <= i["addr"] < L["befgraphics"] + 12 and i["mn"] == "bcs"][0]
        lines[bg["line"] - 1] += "\n\tjsr u38_hsgpatch\t; u38: TSB.HSG's jumps into TSB Neo"
        # D-2.0a: MERGE "x" without a device under the JiffyDOS KERNAL kept SA $6F (absolute LOAD over the program in
        # TSB Neo); Ultra sets secondary address 0 before MERGE's LOAD, so it always appends
        mg = [i for i in self.ins if L["befmerge"] <= i["addr"] < L["befmerge"] + 12 and i["mn"] == "jsr"
              and i["opnd"] == "merge1"][0]
        lines[mg["line"] - 1] += "\n\tlda #0\t\t; u38 (D-2.0a): secondary address 0, MERGE always appends\n\tsta $b9"
        # --- B4 hooks: the code is in bank U38_B4_BANK (additions/ultra38/b4.a), the RAM part in c7.a ------------
        self.b4extra = collections.defaultdict(list)
        pm, ps = part_of(L["befmem"]), part_of(L["sysload"])
        # MEM RESERVE n (provisional): MEM followed by " " or "R" goes to bank 8 (TSB Neo's MEM otherwise)
        n_ = ln_of("befmem")
        assert re.match(r"^\s*lda \(progz\),y", lines[n_]) and re.match(r"^\s*bpl memnrml", lines[n_ + 1])
        lines[n_] += ("\n\tcmp #$20\t\t; u38 (B4): MEM RESERVE n\n\tbeq u38_mresj\n\tcmp #$52\n\tbne u38_mresn\n"
                      "u38_mresj\tjmp u38_fjmres__%s\nu38_mresn\tlda (progz),y" % pm)
        self.b4extra[pm].append("u38_fjmres__%s\t+FJ u38_memres, U38_B4_BANK" % pm)
        # LOAD: the KERNAL's LOAD as a call, then LOAD's automatic reservation (from the end address); with
        # U38_NEOCHECK also the start address of a ,1 file read first and the LOAD-time Neo-only rules
        n_ = ln_of("sysload")
        assert re.match(r"^\s*sty \$ba", lines[n_])
        if NEOCHECK: lines[n_] += "\n\tlda #0\t\t; u38 (B4): TSB's LOAD name,dev,sa,addr?\n\tsta u38_ldaddr"
        while not re.match(r"^\s*jsr bloadadr", lines[n_]): n_ += 1
        if NEOCHECK: lines[n_] += "\n\tinc u38_ldaddr"
        while not re.search(r"\bjmp \$f4a5\b|\bjmp rx_f4a5\b", lines[n_]): n_ += 1
        lines[n_] = (("\tjsr u38_fcldpre__%s\t; u38 (B4): start address of a ,1 file\n" % ps if NEOCHECK else "") +
                     "\tjsr u38_rcload__%s\t; u38 (B4): the KERNAL's LOAD\n"
                     "\tjmp u38_fjldpost__%s\t; reservation (Neo-only rules), back to the caller" % (ps, ps))
        self.b4extra[ps] += (["u38_fcldpre__%s\t+FC u38_ldpre, U38_B4_BANK, %d" % (ps, self.bank[ps])] if NEOCHECK else []) + [
                             "u38_rcload__%s\t+RC $f4a5, %d" % (ps, self.bank[ps]),
                             "u38_fjldpost__%s\t+FJ u38_ldpost, U38_B4_BANK" % ps]
        # D!POKE: the Ultra memory check on its address
        n_ = ln_of("befdpoke")
        while not re.match(r"^\s*sta helpvec\+1", lines[n_]): n_ += 1
        lines[n_] += "\n\tjsr u38_dpchk\t; u38 (B4): ?ILLEGAL ULTRA ACCESS beyond the reservation (addr and addr+1)"
        # TSB error 46: ?ILLEGAL ULTRA ACCESS ERROR (decided wording; ON ERROR / ERRN as the others)
        n_ = ln_of("tsbfd")
        lines[n_ - 1] += '\ntsbfe\t!tx "illegal ultra accesS"\t; 46 / $2e (TSB Ultra, B4)'
        n_ = ln_of("fehlmtab")
        assert lines[n_].rstrip().endswith("tsbfd"), lines[n_]
        lines[n_] = lines[n_].rstrip() + ",tsbfe"
        # B4 decision 2: SCRSV/SCRLD's parameter code is flash now, its byte loops stay RAM (part S). Flow between them:
        # befscrld's "bne ss1" (always taken) and befscrsv's fall-through into ss1 become jumps; ss3's "beq bend"
        # gets its own rts. The bytes TSB Neo modifies in the flash code are RAM variables (u38_skipslo/shi: $20 = JSR
        # bsout, $2C = skip it; u38_vramhi, u38_bmphi: the high bytes); its stores into the RAM loops stay as they are.
        def sline(label, k=0):
            return ln_of(label) - 1 + k
        n_ = sline("befscrld")
        while not re.match(r"^\s*bne ss1\b", lines[n_]): n_ += 1
        lines[n_] = re.sub(r"bne ss1", "jmp ss1\t; u38: ss1 is RAM (part S)", lines[n_])
        n_ = sline("befscrsv")
        while not re.match(r"^\s*lda #\$d2\b", lines[n_]): n_ += 1
        lines[n_] += "\n\tjmp ss1\t\t; u38: (TSB Neo falls through) ss1 is RAM (part S)"
        for v in ("skipslo", "skipshi"):
            setline(v, r"^%s\tjsr bsout" % v, "%s\tpha\t\t; u38: TSB Neo patched this jsr into bit (RAM flag)\n"
                    "\tlda u38_%s\n\tcmp #$2c\n\tpla\n\tbcs +\n\tjsr bsout\n+" % (v, v))
        setline("vramhi", r"^vramhi\tlda #\$04", "vramhi\tlda u38_vramhi")
        n_ = sline("bmphi")
        while not re.match(r"^\+\s*ldx #\$e0\b", lines[n_]): n_ += 1
        lines[n_] = re.sub(r"ldx #\$e0", "ldx u38_bmphi", lines[n_])
        n_s = 0
        for n_ in range(sline("scrsvdef"), sline("befmmob")):
            t2 = re.sub(r"\b(st[axy])\s+(skipslo|skipshi)\b", r"\1 u38_\2", lines[n_])
            t2 = re.sub(r"\b(st[axy])\s+(vramhi|bmphi)\+1\b", r"\1 u38_\2", t2)
            n_s += t2 != lines[n_]; lines[n_] = t2
        assert n_s == 8, n_s
        n_ = sline("ss3")
        while not re.match(r"^\s*beq bend\b", lines[n_]): n_ += 1
        lines[n_] = lines[n_].replace("beq bend", "beq +\t\t; u38: bend is flash")
        while not re.match(r"^\s*rts\b", lines[n_]): n_ += 1
        lines[n_] = "+" + lines[n_]
        # every branch between parts must be one rewritten above (a branch to another bank or RAM would go wrong)
        cross = [i for i in self.ins if i["mode"] == "rel" and part_of(i["addr"]) != "other"
                 and part_of(i["addr"]) != part_of(i["addr"] + 2 + (i["val"] - 256 if i["val"] >= 128 else i["val"]))]
        bad = [(hex(i["addr"]), i["src"]) for i in cross if re.search(r"\b(bne ss1|beq bend)\b", i["src"]) is None]
        assert not bad, ("branches between parts", bad)
        # MEMPEEK and the REU DMA trigger switch the KERNAL (and the ROMs) off around one access: RAM helpers
        n0 = ln_of("fnmempeek")
        blk = [i for i in self.ins if L["fnmempeek"] < i["addr"] < L["fnmempeek"] + 20]
        sei = [i for i in blk if i["mn"] == "sei"][0]; cli = [i for i in blk if i["mn"] == "cli"][0]
        for i in blk:
            if sei["addr"] <= i["addr"] <= cli["addr"]: lines[i["line"] - 1] = ""
        lines[sei["line"] - 1] = "\tjsr u38_mempeek\t; u38: PEEK with the ROMs off, in RAM ($C7xx)"
        ex = [i for i in self.ins if L["execdma"] < i["addr"] < L["execdma"] + 24]
        s1 = [i for i in ex if i["mn"] == "sei"][0]; c1 = [i for i in ex if i["mn"] == "cli"][0]
        pl = [i for i in ex if i["mn"] == "pla"][0]
        for i in ex:
            if s1["addr"] <= i["addr"] <= c1["addr"]: lines[i["line"] - 1] = ""
        lines[s1["line"] - 1] = re.match(r"^([+-]*)", lines[s1["line"] - 1] or "").group(1) + \
            "++\tjsr u38_dma\t; u38: REU DMA through $FF00 with the KERNAL off, in RAM\n\tpla"
        # --- O1 / O2: the hot BASIC vectors go to RAM fast paths; flash entry points after their CHRGET -----------
        setline("tsbvecs", r"u_igone,u_ieval", "f_igone,f_ieval")
        sg = [i for i in self.ins if L["sgetari"] < i["addr"] < L["sgetari"] + 12 and i["mn"] == "bcs"][0]
        lines[sg["line"] - 1] = "u38_sgari7" + lines[sg["line"] - 1]
        sd = [i for i in self.ins if L["sintprt0"] < i["addr"] < L["sintprt0"] + 6 and i["opnd"] == "stateofdo"][0]
        # stateofdo (DO/ELSE/DONE, part C) may drop its caller's return (do2: pla pla) and continue: sintprt0 pushes
        # a plain return to c_sbret (common block, back to its bank) and jumps through c_sbdo, no far-call frame
        lines[sd["line"] - 1] = ("u38_sbdo\tsta t_a\t; u38: jsr stateofdo, one 2-byte frame (do2 pulls it)\n"
                                 "\tlda #>(c_sbret - 1)\n\tpha\n\tlda #<(c_sbret - 1)\n\tpha\n\tlda t_a\n"
                                 "\tjmp c_sbdo\nu38_sbcont")
        # --- O3: TSB's ROM-call helper without the port save/restore and the $54 JMP ------------------------------
        p0, p1 = ln_of("pspeibe"), ln_of("prestor")
        end = p1
        while not re.match(r"^\s*rts\b", lines[end - 1]): end += 1
        for n in range(p0 - 1, end): lines[n] = ""
        lines[p0 - 1] = ("pspeibe\tpha\t\t; u38 (O3): target into the stub's jump vector, no port save\n"
                         "\tlda romtable,x\n\tsta jv+1\n\tlda romtable+1,x\n\tsta jv+2\n\tpla\n\tldx $ff\n\tjsr rc_pspe")
        lines[p1 - 1] = "prestor\tpha\n\tlda #0\n\tsta $ff\n\tpla"
        lines[end - 1] = "\trts"
        # --- rename thunk references per part; port helpers called from another part -> per-bank copy ---------------
        refs = collections.defaultdict(set)
        TH = re.compile(r"\b((?:rc|rx|rt|rcs|fc|fj|ft)_\w+|rc_help|rc_pspe|romrd_a32[67]|tsberrs_u38|ev_csg|ev_getdbl|"
                        r"h_ora|h_and|h_eor|h_tst|h_chrand|u38_setvec|u38_toul3go|rv_renum|rv_place|u38_rd20|u38_extpatch|u38_strout|u38_igojmp|u38_hsgpatch)\b")

        def rename(text, part):
            out_l = []
            for sub in text.split("\n"):
                code, sep, com = sub.partition(";")

                def ren(m):
                    nm = m.group(1)
                    if nm.endswith("__A") and nm[:-3] in ("rv_renum", "rv_place", "fj_befrenum", "fj_befplace"):
                        refs["A"].add(nm[:-3]); return nm
                    base = re.sub(r"__\w+$", "", nm)
                    refs[part].add(base); return base + "__" + part
                code = TH.sub(ren, code)
                for h in ("kerromein", "charen0", "charen1"):
                    if re.search(r"\b(jsr|jmp)\s+%s\b" % h, code) and part_of(L[h]) != part:
                        code = re.sub(r"\b%s\b" % h, h + "__" + part, code); refs[part].add(h)
                out_l.append(code + sep + com)
            return "\n".join(out_l)
        for n in range(len(lines)):
            lines[n] = rename(lines[n], lpart[n + 1])
        # NRM writes the dispatch values that bank A's dispatcher jumps through: bank A's far-jump thunks
        for n in range(len(lines)):
            if re.search(r"#[<>]fj_bef(renum|place)__\w-1", lines[n]):
                lines[n] = re.sub(r"(fj_bef(?:renum|place))__\w-1", r"\1__A-1", lines[n])
                refs["A"] |= {"fj_befrenum", "fj_befplace"}
        refs["A"] |= {"rv_renum", "rv_place", "fj_befrenum", "fj_befplace"}
        # --- calls into helpers copied into the caller's bank ---------------------------------------------------
        neo = open(self.rep[:-4] + ".bin", "rb").read()
        self.cur_lines = lines
        self.datacopies = collections.defaultdict(dict)
        copies = collections.defaultdict(set)            # part -> set of hot roots copied there
        for i in self.ins:
            sp = part_of(i["addr"])
            if sp not in self.bank or i["mn"] not in ("jsr", "jmp") or i["mode"] != "abs" or i["kind"] != "label": continue
            t = i["val"]
            if part_of(t) in self.bank and part_of(t) != sp and t in self.hot:
                root = [r for r, c in self.hotroots.items() if t in c]
                assert root, hex(t)
                copies[sp].add(root[0] if t in self.hotroots else min(root))
                n = i["line"] - 1
                lab = re.match(r"^\w+", i["opnd"]).group(0)
                lines[n] = re.sub(r"\b(jsr|jmp)(\s+)%s\b" % re.escape(lab), r"\1\2%s__c%s" % (lab, sp), lines[n])
                self.notes["call to a helper copied into the bank"] += 1
        # transitive: a copied helper that calls a helper of another part needs that one copied too
        changed = True
        while changed:
            changed = False
            for part in list(copies):
                for r in list(copies[part]):
                    for a in self.hotroots[r]:
                        ii = self.byaddr.get(a)
                        if not ii or ii["mn"] not in ("jsr", "jmp") or ii["mode"] != "abs" or ii["kind"] != "label": continue
                        t = ii["val"]
                        if t in self.hot and part_of(t) != part_of(r) and part_of(t) != part and part_of(t) in self.bank:
                            rt_ = t if t in self.hotroots else min(x for x, c in self.hotroots.items() if t in c)
                            if rt_ not in copies[part]: copies[part].add(rt_); changed = True
        self.copies = copies
        # --- data tables read from another flash part: a copy in the reading bank ------------------------------
        laddrs = sorted(set(a for n_, a in L.items() if 0x8000 <= a < 0xD000))

        def tabcopy(part, name):
            self.datacopies[part].setdefault(name, self.table_text(name, part))
        codelabels = set(i["addr"] for i in self.ins)
        RD = re.compile(r"\b((?:lda|ora|and|eor|cmp|adc|sbc|ldx|ldy|bit)\s+)([A-Za-z_]\w*)(?=[,+\-\s;]|$)")

        def tables(text, part):
            def ren2(m):
                name = m.group(2)
                if name not in L or not (0x8000 <= L[name] < 0xD000) or L[name] in codelabels: return m.group(0)
                if name in RAMVARS: return m.group(0)
                if part_of(L[name]) in (part, "R", "other") or part_of(L[name]) not in self.bank: return m.group(0)
                tabcopy(part, name); self.notes["data table read across banks -> copy"] += 1
                return m.group(1) + name + "__" + part
            out_l = []
            for sub in text.split("\n"):
                code, sep, com = sub.partition(";")
                out_l.append(RD.sub(ren2, code) + sep + com)
            return "\n".join(out_l)
        for n in range(len(lines)):
            if lpart[n + 1] in self.bank: lines[n] = tables(lines[n], lpart[n + 1])
            elif lpart[n + 1] == "S":
                bad = [m.group(2) for m in RD.finditer(lines[n].split(";")[0]) if m.group(2) in L
                       and 0x8000 <= L[m.group(2)] < 0xD000 and part_of(L[m.group(2)]) in self.bank
                       and L[m.group(2)] not in codelabels]
                assert not bad, ("RAM part S reads flash tables", bad, lines[n])
        # --- helper copies: the source lines of each copied closure, labels renamed --------------------------------
        self.copytext = {}
        for part, rts in copies.items():
            # runs of consecutive instructions of the closures; runs joined where a branch or an anonymous label
            # reference crosses between them (anonymous labels then resolve as in the original)
            addrs = sorted(set(a for r in rts for a in self.hotroots[r]))
            order = {i["addr"]: k for k, i in enumerate(self.ins)}
            runs = []
            for a in addrs:
                if runs and order[a] == order[runs[-1][-1]] + 1: runs[-1].append(a)
                else: runs.append([a])
            changed = True
            while changed:
                changed = False
                where = {a: k for k, r in enumerate(runs) for a in r}
                for k, r in enumerate(runs):
                    for a in r:
                        ii = self.byaddr[a]
                        tgt = None
                        if ii["mode"] == "rel":
                            off = ii["val"] - 256 if ii["val"] >= 128 else ii["val"]; tgt = a + 2 + off
                        elif ii["mn"] in ("jsr", "jmp") and re.match(r"^[+-]+$", ii["opnd"]): tgt = ii["val"]
                        if tgt is None or where.get(tgt) == k: continue
                        j = where.get(tgt)
                        if j is None: raise SystemExit("copy of %04x: branch target %04x not copied" % (a, tgt))
                        lo_, hi_ = min(j, k), max(j, k)
                        merged_run = sorted(set(x for rr in runs[lo_:hi_ + 1] for x in rr))
                        # fill the gap: every instruction between
                        full = [self.ins[q]["addr"] for q in range(order[merged_run[0]], order[merged_run[-1]] + 1)]
                        runs[lo_:hi_ + 1] = [full]; changed = True
                        break
                    if changed: break
            merged = []
            for r in runs:
                lo = self.lnum[r[0]]; hi = self.lnum[r[-1]]
                if merged and lo <= merged[-1][1] + 1: merged[-1][1] = max(hi, merged[-1][1])
                else: merged.append([lo, hi])
            txt = []
            defs = set()                     # every label defined in this bank's copies
            for lo, hi in merged:
                for l_ in "\n".join(lines[lo - 1:hi]).split("\n"):
                    m = re.match(r"^([A-Za-z_][\w.]*)", l_)
                    if m and m.group(1) not in neoinventory.OPS_MN: defs.add(m.group(1))
            for lo, hi in merged:
                block = lines[lo - 1:hi]
                q = lpart[lo]
                t_ = "\n".join(block)
                # thunks, helpers and table copies of part q become this bank's; helper copies made for q too
                def swap(m):
                    base = m.group(1)
                    if base in L and L[base] not in codelabels and 0x8000 <= L[base] < 0xD000:
                        tabcopy(part, base); return base + "__" + part
                    refs[part].add(base); return base + "__" + part
                t_ = re.sub(r"\b([A-Za-z_]\w*?)__%s\b" % q, swap, t_)

                def swapc(m):
                    base = m.group(1)
                    return base if base in L and part_of(L[base]) == part else base + "__c" + part
                t_ = re.sub(r"\b([A-Za-z_]\w*?)__c%s\b" % q, swapc, t_)
                out_l = []
                for sub in t_.split("\n"):
                    code, sep, com = sub.partition(";")
                    for d in sorted(defs, key=len, reverse=True):
                        code = re.sub(r"\b%s\b" % re.escape(d), d + "__c" + part, code)
                    out_l.append(code + sep + com)
                t_ = tables("\n".join(out_l), part)
                txt.append("; copy of %s lines %d-%d (part %s)\n%s" % ("tsbneo.a", lo, hi, q, t_))
            self.copytext[part] = "\n".join(txt)
        # --- labels for targets that have none in TSB Neo's source ------------------------------------------------
        for x in list(self.fc) + list(self.fj) + list(self.ft):
            if re.match(r"^L[0-9a-f]{4}$", x[3:]): self.extra_labels.add(x[3:])
        for n_ in sorted(self.extra_labels):
            a = int(n_[1:], 16)
            assert a in self.byaddr, n_
            ln = self.byaddr[a]["line"] - 1
            lines[ln] = n_ + "\t; u38: label for a jump target\n" + lines[ln]
        # --- part blocks: !pseudopc per part (flash at $A000, S at U38_C7_AT) -------------------------------------
        code_parts = sorted([p_ for p_ in PARTS if p_[0] != "R"], key=lambda p_: p_[1])

        def first_line(addr):     # the line after the previous byte's line (labels and comments go along)
            return max([r[0] for r in self.rows if r[1] < addr] or [0]) + 1
        marks = collections.defaultdict(list)
        rno, nr = {}, collections.Counter()
        for p_ in code_parts: rno[p_] = nr[p_[0]]; nr[p_[0]] += 1
        for p_ in code_parts:
            k, s_, e, b = p_; n = rno[p_]
            if not (k == "A" and n == 0): marks[first_line(s_)].append(("open", k, b, n))
            marks[first_line(e)].append(("close", k, b, n))
        # real addresses: the flash parts are assembled from real $5000 on (their real place does not matter, only
        # their bytes); TSB Neo's data at $C000-$CFFF keeps its exact addresses; the two flash parts from Neo's $C000
        # area get real slots at $A000/$A800 and the data after them goes on at its Neo address
        inr = {k: (s_ >= 0xC000) for k, s_, e, b in code_parts}
        slot = iter([0xB000, 0xB800])
        ends = {k: e for k, s_, e, b in code_parts}
        # labels per range n: part<k>_r<n> / _r<n>_end real, part<k>_p<n> / _p<n>_end pseudo; part<k>_real (first
        # range), part<k>_end and part<k>_real_end (last range) as for a one-range part
        outl = []
        for i, el in enumerate(lines):
            for kind, k, b, n in sorted(marks.get(i + 1, []), key=lambda x: x[0] == "open"):
                last = n == nr[k] - 1
                if kind == "close":
                    outl.append("part%s_p%d_end\n%s}\npart%s_r%d_end%s" % (
                        k, n, "part%s_end\n" % k if last else "", k, n, "\npart%s_real_end" % k if last else ""))
                    if inr[k]: outl.append("\t* = $%04x\t; TSB Neo's data goes on at its address" % ends[k])
                else:
                    if inr[k]: outl.append("\t* = $%04x\t; real slot of part %s" % (next(slot), k))
                    base = ("$a000" if b else "U38_C7_AT") if n == 0 else "part%s_p%d_end" % (k, n - 1)
                    outl.append("%spart%s_r%d\n!pseudopc %s {\t; part %s%s, range %d\npart%s_p%d" % (
                        "part%s_real\n" % k if n == 0 else "", k, n, base, k,
                        " (bank %d)" % b if b else " (RAM)", n, k, n))
            if re.match(r"^\s*\*\s*=\s*\$8000", el):
                outl.append("\t* = $6000\t; u38: real place of the flash parts (labels: !pseudopc)")
                outl.append("partA_real\npartA_r0\n!pseudopc $a000 {\t; part A (bank 1)\npartA_p0")
                continue
            if '!src "memhook.inc"' in el: outl.append("\t* = $c000\t; TSB Neo's $C000-$CFFF at its addresses (RAM)")
            outl.append(el)
        # --- start-up screen, MEMSIZ, GO hook --------------------------------------------------------------------
        txt = "\n".join(outl)
        txt = re.sub(r"(\nipr4\s+jsr chrgot[^\n]*\n\s*jmp )rx_a7e7__A", r"\1u38_ipr4__A\t; u38: GO / POKE / SYS", txt)
        assert "u38_ipr4__A" in txt
        # RUN (ipr3): KERNAL vectors back after RESTOR (1 Jan 2027); with U38_NEOCHECK the Neo-only check first. NEW, RUN
        # and CLR keep the reservation (Fafa, 30 Nov)
        txt, k_ = re.subn(r"\nipr3\tsty doindex", "\nipr3" +
                          ("\tjsr u38_runchk__A\t; u38 (B4): RUN: Neo-only check\n" if NEOCHECK else "") +
                          "\tjsr u38_vecrun__A\t; u38: RUN: KERNAL vectors back after RESTOR\n\tsty doindex", txt)
        assert k_ == 1
        refs["A"].add("rx_a7e7")
        txt = txt.replace("\tldy #$80\n\tjsr $fd8c", "\tldy #$a0\t; Ultra: MEMSIZ $A000\n\tjsr $fd8c")
        assert "ldy #$a0" in txt
        txt, n1 = re.subn(r"(sidrescue\s+lda #\$d4\s*\n\s+sta mregadr\+1\s*\n\s+jmp )\S+", r"\1u38_banner__A", txt)
        txt, n2 = re.subn(r"dscbmout\s+ldy #0[^\n]*\n-\s+lda tuned,y",
                          "dscbmout\tjmp endsmb\t; Ultra: no \"tuned\"\n-\t!byte $ea,$ea", txt)
        txt, n3 = re.subn(r"(\n\s+!wo )newopen\b", r"\1newopen_ram", txt)
        txt, n4 = re.subn(r"\n\s+!fill 24[^\n]*mind the gap",
                          "\n" + GAP_HELPERS + "\t!fill $c400 - *, 0\t; rest of the gap (proctable at $C400)", txt)
        assert (n1, n2, n3, n4) == (1, 1, 1, 1), (n1, n2, n3, n4)
        os.makedirs(out, exist_ok=True)
        open(os.path.join(out, "tsbneo.a"), "w", encoding="latin-1").write(txt)
        for f in ("memhook.inc", "MD_memhook.inc"):
            open(os.path.join(out, f), "wb").write(open(os.path.join(ROOT, "TSBneo", f), "rb").read())
        open(os.path.join(out, "core38.a"), "w").write(open(os.path.join(ROOT, "additions/ultra38/core38.a")).read())
        open(os.path.join(out, "b4.a"), "w").write(open(os.path.join(ROOT, "additions/ultra38/b4.a")).read())
        import neolabels
        n8, c8, pab = neolabels.sets()
        def rows_(b):
            return "\n".join("\t!byte " + ",".join("$%02x" % x for x in b[i:i + 16]) for i in range(0, len(b), 16))
        open(os.path.join(out, "b4data.a"), "w").write(
            "; generated by tools/u38gen.py from tools/neolabels.py: TSB Neo's addresses for the Neo-only check\n"
            "b4_neo8\t; NEO8: labels and corpus patch points in $8000-$9FFF, one bit per address (MSB first)\n%s\n"
            "b4_code8\t; CODE8: labels that start an instruction (rule 2)\n%s\n"
            "b4_pab\t!word %s\t; PATCH_AB: corpus patch points in $A000-$BFFF\nb4_pab_end\n" % (
                rows_(neolabels.bitmap(n8)), rows_(neolabels.bitmap(c8)), ", ".join("$%04x" % a for a in sorted(pab))))
        # --- extras per bank, the common block, the RAM image at U38_C7_AT --------------------------------------
        ex = []
        common_r = []
        prevreal = None
        for k, b in part_keys():
            sect = self.extras(k, b, refs[k])
            if b:
                ex.append("\n; ---- bank %d extras (part %s)\n\t* = %s\n%s_x_real\n!pseudopc %s_end {\n%s_x_start\n%s\n%s\n"
                          "%s_x_end\n}\n%s_x_real_end" % (b, k, "$1200" if not ex else prevreal + "_x_real_end", k, "part" + k, k,
                                                         sect, self.copytext.get(k, ""), k, k))
                prevreal = k
            else:
                common_r.append(sect)
        open(os.path.join(out, "extras.a"), "w").write("\n".join(ex) + "\n")
        open(os.path.join(out, "u38_flash.a"), "w").write(FLASH_TOP)
        open(os.path.join(out, "checks.a"), "w").write("".join(
            '!if %s_x_end > common_start { !error "part %s (bank %d) overflows into the common block" }\n' % (k, k, b)
            for k, b in part_keys() if b) + '!if partS_real_end > $c000 { !error "flash parts overflow real $C000" }\n' + '!if %s_x_real_end > $6000 { !error "extras overflow into the flash parts (real $6000)" }\n' % prevreal + '!if c7_end > $%04x { !error "RAM helpers overflow $C9CE" }\n' % U38_C7_END +
            # c7.a is assembled at real $0e00, the first extras at real $1200: no silent overwriting between them
            '!if $0e00 + c7_end - c7_start > A_x_real { !error "RAM helpers overwrite the extras (real addresses)" }\n')
        import json
        json.dump(PARTS, open(os.path.join(out, "parts.json"), "w"))
        eb = {"IGONE": "sbasbef", "IEVAL": "sgetari", "IERROR": "warmstart", "IMAIN": "sloop", "ICRNCH": "tokenize",
              "IQPLOP": "slist", "BRK": "sbrk", "LOAD": "sysload", "SAVE": "syssave", "IRQ": "sirq", "NMI": "snmi",
              "SBDO": "stateofdo"}
        open(os.path.join(out, "entrybanks.a"), "w").write(
            "".join("\tU38_%s_BANK = %d\n" % (k, self.bank[part_of(L[v])]) for k, v in eb.items()) +
            "\tU38_LAUNCH_BANK = %d\t; ROML bank of the launcher (SYS 64738)\n" % U38_LAUNCH_BANK +
            "\tU38_B4_BANK = %d\t; phase B4 code (b4.a)\n\tBK_ENDSMB = %d\n\tBK_MEMNRML = %d\n" % (
                U38_B4_BANK, self.bank[part_of(L["endsmb"])], self.bank[part_of(L["memnrml"])]) +
            ("\tU38_NEOCHECK = 1\t; the Neo-only check (pending, future release)\n" if NEOCHECK else ""))
        open(os.path.join(out, "common.a"), "w").write(
            "\t* = $0400\n!pseudopc $%04x {\ncommon_start\n\t+U38_COMMON\n%s\ncommon_end\n}\n" % (COMMON_AT, "\n".join(common_r)))
        open(os.path.join(out, "c7.a"), "w").write(C7_IMAGE)
        return refs

    def table_text(self, name, part):
        """A copy of TSB Neo's data table at label name, from the source (so address tables hold flash addresses):
        the lines from the label on, at least 64 bytes or to the next label, data lines only. Labels defined in
        the copy get the suffix __t<part>; the table itself is name__<part>."""
        a0 = self.labels[name]
        nxt = min([a for a in self.labels.values() if a > a0] or [a0 + 64])
        need = max(nxt - a0, 64)
        rows = [r for r in self.rows if r[1] >= a0]
        start = min(r[0] for r in rows if r[1] == a0)
        # the label may stand on its own line before its first data line
        for k in range(start, max(1, start - 3) - 1, -1):
            if re.match(r"^%s\b" % re.escape(name), self.lines[k - 1]): start = k; break
        out, covered, lno = [], 0, start
        byline = {}
        for r in self.rows: byline.setdefault(r[0], []).append(r)
        codel = set(i["line"] for i in self.ins)
        while covered < need and lno <= len(self.lines):
            if lno in codel: break
            src = self.cur_lines[lno - 1]
            code, sep, com = src.partition(";")
            m = re.match(r"^([A-Za-z_][\w.]*)", code)
            if m and m.group(1) not in neoinventory.OPS_MN:
                nm = m.group(1)
                code = (name + "__" + part if nm == name else nm + "__t" + part + "_" + name) + code[m.end():]
            if re.match(r"^\s*(!if|\}|\*\s*=|!pseudopc|!src)", code): break
            out.append(code.rstrip())
            for r in byline.get(lno, []): covered += len(r[2]) if not src.split(";")[0].strip().startswith("!fill") else 0
            if re.match(r"^\s*!fill", code): break
            lno += 1
        assert out and (name + "__" + part) in "\n".join(out), (name, part, out[:3])
        return "; copy of TSB Neo's table %s (data, flash addresses)\n" % name + "\n".join(out)

    def need_label(self, a):
        """A label for TSB Neo's instruction at a (an existing one, or a new Lxxxx inserted into the source)."""
        n = self.name_of(a)
        if n.startswith("L") and re.match(r"^L[0-9a-f]{4}$", n): self.extra_labels.add(n)
        return n

    def extras(self, k, b, names):
        bk = str(b) if b else "-1"
        out = []
        for full in sorted(names):
            n = full
            S = "__" + k
            if n in self.rc: out.append("%s%s\t+RC $%04x, %s" % (n, S, self.rc[n], bk))
            elif n == "rx_a447":    # TSB error text (in flash) printed by the BASIC ROM: copy it to $0200 first
                out.append("rx_a447%s\n\tldy #0\n-\tlda ($22),y\n\tsta $0200,y\n\tiny\n\tasl\n\tbcc -\n\tlda #$00\n\tsta $22\n"
                           "\tlda #$02\n\tsta $23\n\t+RX $a447" % S)
            elif n in self.rx: out.append("%s%s\t+RX $%04x" % (n, S, self.rx[n]))
            elif n in self.rt:
                out.append("%s%s\t+RT rc_%04x%s" % (n, S, self.rt[n], S))
                if ("rc_%04x" % self.rt[n]) not in names: out.append("rc_%04x%s\t+RC $%04x, %s" % (self.rt[n], S, self.rt[n], bk))
            elif n in self.rcs: out.append("%s%s\t+RCS $%04x, %s" % (n, S, self.rcs[n], bk))
            elif n in self.fc: t, tb, _ = self.fc[n]; out.append("%s%s\t+FC %s, %d, %s" % (n, S, n[3:], tb, bk))
            elif n in self.fj: t, tb = self.fj[n]; out.append("%s%s\t+FJ %s, %d" % (n, S, n[3:], tb))
            elif n in ("fj_befrenum", "fj_befplace"):
                t = self.labels[n[3:]]; out.append("%s%s\t+FJ %s, %d" % (n, S, n[3:], self.bank[part_of(t)]))
            elif n in self.ft:
                t, tb = self.ft[n]; out.append("%s%s\tjsr fc_%s%s\n\trts" % (n, S, n[3:], S))
                if ("fc_" + n[3:]) not in names: out.append("fc_%s%s\t+FC %s, %d, %s" % (n[3:], S, n[3:], tb, bk))
            elif n in ("ev_csg", "ev_getdbl"):
                t = "csgetari1" if n == "ev_csg" else "getdouble"
                tp = part_of(self.labels[t])
                if tp == k:
                    out.append(SPECIAL[n].replace("{S}", S).replace("{B}", bk))
                elif n == "ev_csg":      # the TSB function chain is in another bank: far jump after the frame
                    out.append("ev_csg%s\t+EV_JMP ev_fj%s\nev_fj%s\t+FJ csgetari1, %d" % (S, S, S, self.bank[tp]))
                else:                    # far call: EV_PUSH leaves the caller's return on top, the FC thunk returns there
                    out.append("ev_getdbl%s\t+EV_PUSH ev_fc%s\nev_fc%s\t+FC getdouble, %d, %s" % (S, S, S, self.bank[tp], bk))
            elif n == "u38_toul3go":
                t = self.toul3
                out.append("u38_toul3go%s\n\tphp\n\tpha\n\tlda u38_toul3\n\tcmp #$f7\n\tbeq ++\n\tcmp #$25\n\tbeq +\n\tpla\n\tplp\n"
                           "\t%s\n+\tpla\n\tplp\n\t%s\n++\tpla\n\tplp\n\t%s" % (S, t[0x2C], t[0x25], t[0xF7]))
            elif n in SPECIAL:
                txt = SPECIAL[n].replace("{S}", S).replace("{B}", bk).replace(
                    "{TB}", str(self.bank[part_of(self.labels["tsbf0"])])).replace(
                    "{VB}", str(self.bank[part_of(self.labels["version"])]))
                for tab in re.findall(r"\{(\w+)\}", txt):     # data tables used by a helper: copy if in another part
                    a0 = self.labels[tab]
                    if part_of(a0) == k: txt = txt.replace("{%s}" % tab, tab)
                    else:
                        self.datacopies[k].setdefault(tab, self.table_text(tab, k))
                        txt = txt.replace("{%s}" % tab, tab + "__" + k)
                out.append(txt)
            elif n in ("kerromein", "charen0", "charen1"): out.append(PORTCOPY[n].replace("{S}", S))
            else: raise SystemExit("no thunk for %s in part %s" % (n, k))
        for name, text in sorted(getattr(self, "datacopies", {}).get(k, {}).items()):
            out.append(text)
        if k == "A":
            out.append(SPECIAL_A)
        out += getattr(self, "b4extra", {}).get(k, [])
        if b == U38_B4_BANK:
            out.append('!src "b4.a"\t; phase B4 (additions/ultra38/b4.a)')
        return "\n".join(out)

    extra_labels = set()


FLASH_TOP = r"""; generated by tools/u38gen.py flash -- TSB Ultra (flash build)
	!cpu 6510
	EF_ON		= $07
	BANK_CORE	= 1
	!src "entrybanks.a"
	U38_IGONE	= sbasbef
	U38_IEVAL	= u38_sgari7	; (O1: f_ieval did sgetari's first three instructions)
	U38_IERROR	= warmstart
	U38_IMAIN	= sloop
	U38_ICRNCH	= tokenize
	U38_IQPLOP	= slist
	U38_BRK		= sbrk
	U38_LOAD	= sysload
	U38_SAVE	= syssave
	U38_IRQ		= sirq
	U38_NMI		= snmi
	U38_IGONE2	= u38_sbdo
	U38_HAS_IGONE2	= 1
	U38_C7_AT	= $c750
	!src "core38.a"
	!src "tsbneo.a"
	!src "extras.a"
	!src "common.a"
	!src "c7.a"
	!src "checks.a"
	* = $0c00
	+U38_DF_IMAGE
	+U38_FF_IMAGE
"""
C7_IMAGE = r"""; generated by tools/u38gen.py flash -- RAM helpers at $C750-$C9CE (after part S), copied by the launcher
	* = $0e00
!pseudopc partS_end {
c7_start
	+U38_C7_CORE
; O1: IEVAL fast path (BASIC state): V2 operands never enter flash
f_ieval	lda #0
	sta $0d
	jsr $0073
	bcs +
	jmp $bcf3
+	cmp #$24
	beq ++
	cmp #$25
	beq ++
	cmp #$64
	beq ++
	jmp $ae92
++	jmp u_ieval		; "$", "%", TSB function: sgetari goes on after its CHRGET (A and C kept)
; O2: IGONE fast path (BASIC state): a V2 statement with no ON KEY, DO/ELSE state or TRACE needs no TSB code. This is
; TSB Neo's sbasbef for that case; anything else enters it after its CHRGET (u_igone2) or from the start (u_igone).
f_igone	lda CPU_PORT		; TSB's own "jmp ($0308)" (after THEN, ELSE...) comes in TSB state: full hook
	lsr
	bcc f_ig_all
	tsx
	stx stack
	lda onkeyflag
	bne f_ig_all
	jsr $0073
	ldy doflag
	bne f_ig_tsb
	lda traceflag
	bne f_ig_tsb
	sty autoflag
	lda ($7a),y
	beq f_ig_ns
	bpl f_ig_ch
	cmp #$8b		; IF
	beq f_ig_tsb
	cmp #$8a		; RUN
	beq f_ig_tsb
	cmp #$9c		; CLR
	beq f_ig_tsb
	cmp #$a2		; NEW
	beq f_ig_tsb
	cmp #$cb		; GO
	beq f_ig_tsb
	cmp #$97		; POKE, SYS: the Ultra memory check (B4)
	beq f_poke
	cmp #$9e
	beq f_sys
f_ig_v2	jsr $0079
	jmp $a7e7
f_ig_ch	cmp #$64		; TSB token
	beq f_ig_tsb
	cmp #$3a
	beq f_ig_ns
	jsr $a906		; EXEC without EXEC? (no "=" before ":", as TSB Neo checks)
	sty $22
	ldx #$b2
	jsr $a90b
	cpy $22
	bcc f_ig_v2
f_ig_tsb jmp u_igone2
f_ig_all jmp u_igone
f_ig_ns	jmp $a7ae
; ---- B4 (decision 3b): POKE and SYS (from here or TSB's statement hook, $7a at the token), BASIC state
f_poke	jsr $0073
	jsr $b7eb		; GETNUM: address $14/$15, value X
	jsr u38_uchk
	txa
	ldy #0
	sta ($14),y
	jmp $a7ae
f_sys	jsr $0073
	jsr $ad8a		; FRMNUM
	jsr $b7f7		; GETADR: $14/$15
	jsr u38_uchk
	bcc fs_ram		; in the reservation: run the RAM there (BASIC ROM out)
	lda $14
	cmp #<$fce2
	bne +
	lda $15
	cmp #>$fce2
	bne +
	sei			; SYS 64738: back into TSB Ultra (Fafa, 13 Dec). The cartridge is off here, so the KERNAL
	lda #U38_LAUNCH_BANK	; reset would start a stock C64: launcher bank (CBM80) and 8K mode first; $01 is $37
	sta EF_BANK
	lda #$06
	sta EF_CTRL
	jmp $fce2
+
	jsr $e130		; BASIC's SYS from here on (its rts comes back)
	jmp $a7ae
fs_ram	lda #>(fs_back - 1)
	pha
	lda #<(fs_back - 1)
	pha
	lda $030f
	pha
	lda #$36		; RAM at $A000-$BFFF, KERNAL and I/O; the cartridge stays off
	sta CPU_PORT
	lda $030c
	ldx $030d
	ldy $030e
	plp
	jmp ($0014)
fs_back	php
	pha
	lda #$37
	sta CPU_PORT
	pla
	plp
	jsr $e147		; the registers to $030c-$030f, as BASIC's SYS does
	jmp $a7ae
; $14/$15 in Ultra memory ($A000-$BFFF) beyond the reservation: ?ILLEGAL ULTRA ACCESS ERROR (TSB error 46).
; Else C clear: in the reservation, C set: not Ultra memory. X, Y kept. Also called from flash (TSB state).
u38_uchk lda $15
	cmp #$a0
	bcc uc_no
	cmp #$c0
	bcs uc_no
	lda $14
	cmp u38_umem_lo
	lda $15
	sbc u38_umem_lo+1
	bcs u38_uaerr
	rts
uc_no	sec
	rts
u38_uaerr ldx #46
	jmp ($0300)
u38_dpchk lda helpvec		; D!POKE's address: both bytes (addr, addr+1; Fafa 30 Nov)
	sta $14
	lda helpvec+1
	sta $15
	jsr u38_uchk
	inc $14
	bne +
	inc $15
+	jmp u38_uchk
!ifdef U38_NEOCHECK {
; LOAD (b4.a, Neo-only check): TSB's LOAD with an address?, VERIFY?, start address, the LOAD's file parameters
u38_ldaddr !byte 0
u38_ldver !byte 0
u38_ldst !word 0
u38_ldsv !fill 6, 0
}
; MEMPEEK: one byte from the RAM under every ROM (port $30), and the REU DMA trigger through $FF00
u38_mempeek
	jsr u38_uchk		; B4: Ultra memory beyond the reservation: ?ILLEGAL ULTRA ACCESS ERROR
u38_mempeek_raw
	sei
	lda CPU_PORT
	pha
	lda #$30
	sta CPU_PORT
	lda ($14),y
	tay
	pla
	sta CPU_PORT
	cli
	rts
u38_dma	tax			; A: $30 (no colour RAM) or $35 (colour RAM) during the DMA
	sei
	lda CPU_PORT
	pha
	stx CPU_PORT
	lda $ff00
	sta $ff00
	pla
	sta CPU_PORT
	cli
	rts
; far read: ($22),y from flash bank A (TSB's texts read from code in another bank); N/Z from the byte, X/Y kept
u38_farrd
	php
	sei
	pha
	lda core_bank
	sta u38_frsave
	pla
	sta core_bank
	sta EF_BANK
	lda ($22),y
	pha
	lda u38_frsave
	sta core_bank
	sta EF_BANK
	pla
	plp
	ora #0
	rts
u38_frsave !byte 0
; code-area variables of TSB Neo, in RAM (flash cannot be written)
vecrenum	!word fj_befrenum__A - 1
vecplace	!word fj_befplace__A - 1
u38_toul3	!byte $2c		; USE: offset of the branch at toul3
u38_getpktf	!byte $20		; MOB: $60 = getpktf returns at once
pdot		!byte $36		; PAINT
pstack		!byte $e6
u38_skipslo	!byte $20		; SCRSV: $20 = write the start address low byte, $2c = not (DEF)
u38_skipshi	!byte $20
u38_vramhi	!byte $04		; SCRSV/SCRLD: video RAM page (text), bitmap page
u38_bmphi	!byte $e0
; Ultra memory ($A000-$BFFF, decision 8): bounds of the free area; the feature comes later
u38_umem_lo	!word $a000
u38_umem_hi	!word $c000
u38_bcopy	!fill 64, 0		; reserved for the Ultra-memory block-copy helper (decision 8)
c7_end
}
"""
PORTCOPY = {"kerromein": "kerromein{S}\n\tlda pport\n\tora #2\n\tsta pport\n\trts",
            "charen1": "charen1{S}\n\tlda pport\n\tora #4\n\tsta pport\n\trts",
            "charen0": "charen0{S}\n\tsei\n\tlda pport\n\tand #$fb\n\tsta pport\n\trts"}
SPECIAL = {
    "rc_help": "rc_help{S}\n\tsta t_a\n!if {B} < 0 { lda core_bank } else { lda #{B} }\n\tpha\n\tlda help+1\n\tsta jv+1\n"
               "\tlda help+2\n\tsta jv+2\n\tjmp rc_stub",
    "rc_pspe": "rc_pspe{S}\n\tsta t_a\n!if {B} < 0 { lda core_bank } else { lda #{B} }\n\tpha\n\tjmp rc_stub",
    "romrd_a326": "romrd_a326{S}\t+RC rd_a326, {B}",
    "romrd_a327": "romrd_a327{S}\t+RC rd_a327, {B}",
    "rv_renum": "rv_renum{S}\t\t; RENUMBER's dispatch entry, in RAM (MEM sets bad mode, NRM restores)\n\tlda vecrenum+1\n"
                "\tpha\n\tlda vecrenum\n\tpha\n\trts",
    "rv_place": "rv_place{S}\t\t; PLACE's dispatch entry, in RAM\n\tlda vecplace+1\n\tpha\n\tlda vecplace\n\tpha\n\trts",
    "tsberrs_u38": "tsberrs_u38{S}\n\tldy #0\n\tsty $13\nte_lp{S}\tlda $23\n\tcmp #$a0\n\tbcc te_ram{S}\n\tcmp #$c0\n\tbcs te_ram{S}\n"
                   "\tcmp #$a4\n\tbcs te_tsb{S}\n\tjsr rd22{S}\t; BASIC ROM text ($A19E-$A327)\n\tjmp te_out{S}\n"
                   "te_tsb{S}\tlda #{TB}\t\t; TSB's own text in flash (the message table's bank)\n\tjsr u38_farrd\n\tjmp te_out{S}\n"
                   "te_ram{S}\tlda ($22),y\nte_out{S}\tphp\n\tand #$7f\n\tjsr bsout\n\tiny\n\tplp\n\tbpl te_lp{S}\n\trts\n"
                   "rd22{S}\t+RC rd_22, {B}",
    # ($20),y with the pointer in $A000-$A1FF (V2's keyword table) read from the BASIC ROM; X, Y kept, N/Z from the byte
    "u38_rd20": "u38_rd20{S}\n\tlda $21\n\tcmp #$a0\n\tbcc r20_d{S}\n\tcmp #$a2\n\tbcs r20_d{S}\n\tlda $23\n\tpha\n"
                "\tlda $22\n\tpha\n\tlda $20\n\tsta $22\n\tlda $21\n\tsta $23\n\tjsr r20_rd{S}\n\tsta u38_frsave\n"
                "\tpla\n\tsta $22\n\tpla\n\tsta $23\n\tlda u38_frsave\n\trts\nr20_d{S}\tlda ($20),y\n\trts\n"
                "r20_rd{S}\t+RC rd_22, {B}",
    # INST: TSB.EXT as on the TSB Neo disk calls TSB Neo at $8e3a/$8e31 and jumps to $959f on NRM; patched in RAM
    "u38_extpatch": "u38_extpatch{S}\n\tldx #6\nxp_c{S}\tlda $cf59,x\n\tcmp xp_t{S},x\n\tbne xp_x{S}\n\tdex\n\tbpl xp_c{S}\n"
                    "\tlda $cf69\n\tcmp #$4c\n\tbne xp_x{S}\n\tlda $cf6a\n\tcmp #$9f\n\tbne xp_x{S}\n\tlda $cf6b\n\tcmp #$95\n"
                    "\tbne xp_x{S}\n\tlda #$2c\t\t; jsr basromein -> bit $8e3a (Ultra runs it in TSB state)\n\tsta $cf59\n"
                    "\tlda #<u38_nrmw{S}\t; jsr dec7a: jmp dec7a + allnrm's continuation (flash, this bank)\n"
                    "\tsta $cf67\n\tlda #>u38_nrmw{S}\n\tsta $cf68\n\tlda #$4c\n\tsta $cf66\nxp_x{S}\tclc\n\trts\n"
                    "xp_t{S}\t!byte $20, $3a, $8e, $a9, $00, $a8, $91\n"
                    "u38_nrmw{S}\tlda $7a\n\tbne +\n\tdec $7b\n+\tdec $7a\n\tjmp u38_nrmcont",
    # $ab24 for rtc2: a string in $A000-$BFFF is TSB's own text in flash (RETRACE: version), printed with far reads
    "u38_strout": "u38_strout{S}\n\tlda $23\n\tcmp #$a0\n\tbcc so_rom{S}\n\tcmp #$c0\n\tbcs so_rom{S}\n\tldy #0\n"
                  "so_lp{S}\tcpy $69\n\tbeq so_x{S}\n\tlda #{VB}\t\t; bank of TSB Neo's version text\n\tjsr u38_farrd\n"
                  "\tjsr bsout\n\tiny\n\tbne so_lp{S}\nso_x{S}\trts\nso_rom{S}\tlda $69\nso_rc{S}\t+RC $ab24, {B}",
    # jmp ($0308) in BASIC state (TSB Neo: jsr basromein first)
    "u38_igojmp": "u38_igojmp{S}\n\tphp\n\tsta t_a\n\tlda $0308\n\tsta jv+1\n\tlda $0309\n\tsta jv+2\n\tjmp rx_stub",
    # TSB.HSG ($7400): its IGONE handler goes on at $80eb (sintprt0 after CHRGET) -> u_igone2 (RAM entry, same
    # place in flash); after its own commands "jsr chrgot : jmp $9567" (bef0+3: endsmb) -> "cli : jmp $a7ae"
    "u38_hsgpatch": "u38_hsgpatch{S}\n\tldx #8\nhp_c{S}\tlda $7a07,x\n\tcmp hp_t{S},x\n\tbne hp_x{S}\n\tdex\n\tbpl hp_c{S}\n"
                    "\tldx #5\nhp_d{S}\tlda $7a31,x\n\tcmp hp_u{S},x\n\tbne hp_x{S}\n\tdex\n\tbpl hp_d{S}\n"
                    "\tlda #<u_igone2\n\tsta $7a08\n\tlda #>u_igone2\n\tsta $7a09\n"
                    "\tldx #5\nhp_e{S}\tlda hp_v{S},x\n\tsta $7a31,x\n\tdex\n\tbpl hp_e{S}\n"
                    # D-2.0b (B4): NTSC ($02a6 = 0): the split screen's delay loop one step (5 cycles) longer, so
                    # the switch falls into the border (tests/u38_hsg_split.py); PAL and TSB Neo unchanged
                    "\tlda $02a6\n\tbne hp_x{S}\n\tlda $79ae\n\tcmp #$a2\n\tbne hp_x{S}\n\tlda $79af\n\tcmp #$1b\n"
                    "\tbne hp_x{S}\n\tlda #$1c\t\t; ldx #$1b -> ldx #$1c\n\tsta $79af\n"
                    "hp_x{S}\tclc\n\trts\n"
                    "hp_t{S}\t!byte $4c, $eb, $80, $28, $20, $73, $00, $a2, $0f\n"
                    "hp_u{S}\t!byte $20, $79, $00, $4c, $67, $95\n"
                    "hp_v{S}\t!byte $58, $4c, $ae, $a7, $ea, $ea",
    "ev_csg": "ev_csg{S}\t+EV_JMP csgetari1",
    "ev_getdbl": "ev_getdbl{S}\t+EV_PUSH getdouble",
    "h_ora": "h_ora{S}\n\tpha\n\tlda #$09\n\tsta k_op\n\tpla\n\tjmp k_rmw",
    "h_and": "h_and{S}\n\tpha\n\tlda #$29\n\tsta k_op\n\tpla\n\tjmp k_rmw",
    "h_eor": "h_eor{S}\n\tpha\n\tlda #$49\n\tsta k_op\n\tpla\n\tjmp k_rmw",
    "h_tst": "h_tst{S}\n\tjsr k_rd\n\tand {gbittabs},x\n\trts",
    "h_chrand": "h_chrand{S}\n\tphp\n\tsei\n\tlda CPU_PORT\n\tand #$fb\n\tsta CPU_PORT\n\tlda ($fe),y\n\tpha\n\tlda CPU_PORT\n"
                "\tora #$04\n\tsta CPU_PORT\n\tpla\n\tplp\n\tand $ac\n\trts",
    "u38_setvec": "u38_setvec{S}\n\tldx #$80\n\tstx $9b\t\t; JiffyDOS keys off (as TSB Neo)\n\tlda #<ram_nmi\n\tsta $fffa\n"
                  "\tlda #>ram_nmi\n\tsta $fffb\n\tlda #<u_nmi\n\tsta nmivec\n\tlda #>u_nmi\n\tsta nmivec+1\n"
                  "\tlda #<u_brk\n\tsta brkvec\n\tlda #>u_brk\n\tsta brkvec+1\n\trts",
}


# core bank (part A) additions: start-up screen (12 Nov amendment) and the generic GO with its mode table
SPECIAL_A = r"""
; ---- B4: bank 1 keeps only the quick tests; the start-up screen, GO, the Neo-only check, MEM RESERVE and LOAD's
; checks are in bank U38_B4_BANK (additions/ultra38/b4.a)
u38_ipr4__A
	php
	cmp #$cb		; GO
	beq ui_go
	cmp #$97		; POKE: the Ultra memory check (always-visible RAM, BASIC state)
	beq ui_poke
	cmp #$9e		; SYS: the same, and SYS into the reservation runs RAM
	beq ui_sys
	plp
	jmp rx_a7e7__A
ui_go	plp
	+FJ go_chk, U38_B4_BANK
ui_poke	plp
	+RX f_poke
ui_sys	plp
	+RX f_sys
u38_banner__A	+FJ u38_banner, U38_B4_BANK
u38_vecrdy__A	+FC u38_vecrdy, U38_B4_BANK, 1
u38_vecrun__A	+FC u38_vecrun, U38_B4_BANK, 1
!ifdef U38_NEOCHECK {
u38_runchk__A	+FC u38_runchk, U38_B4_BANK, 1
}
"""


def main(a):
    if a and a[0] == "flash":
        g = FlashGen(); refs = g.build(a[1])
        for k, v in g.notes.most_common(): print(f"{v:5}  {k}")
        if g.mixed: raise SystemExit("far jumps to routines that sometimes return: %s (copy them: FORCE_COPY, or "
                                     "check them: EXIT_ONLY)" % sorted(g.mixed))
        return 0
    g = Gen(); g.classify()
    if a and a[0] == "report":
        for k, v in g.notes.most_common(): print(f"{v:5}  {k}")
        print("rc targets", len(g.rc), "rx targets", len(g.rx), "fc", len(g.fc), "fj", len(g.fj))
        hb = len([i for i in g.ins if i["addr"] in g.hot])
        print("hot closure: %d instructions, %d bytes" % (hb, sum(i["len"] for i in g.ins if i["addr"] in g.hot)))
        reach, bad = g.irq_check()
        print("IRQ handler reach: %d instructions, stub calls: %s" % (len(reach), [b["src"] for b in bad]))
        return 0
    if a and a[0] == "b21":
        out = a[1]; os.makedirs(out, exist_ok=True)
        reach, bad = g.irq_check()
        if bad: raise SystemExit("IRQ handler makes stub calls: %s" % [b["src"] for b in bad])
        txt = g.source().replace("\tldy #$80\n\tjsr $fd8c", "\tldy #$60\t; B2.1 spike: MEMSIZ $6000 (thunks above)\n\tjsr $fd8c")
        assert "ldy #$60" in txt
        open(os.path.join(out, "tsbneo.a"), "w", encoding="latin-1").write(txt)
        for f in ("memhook.inc", "MD_memhook.inc"):
            open(os.path.join(out, f), "wb").write(open(os.path.join(ROOT, "TSBneo", f), "rb").read())
        open(os.path.join(out, "thunks.a"), "w").write(g.thunks())
        open(os.path.join(out, "core38.a"), "w").write(open(os.path.join(ROOT, "additions/ultra38/core38.a")).read())
        open(os.path.join(out, "u38_b21.a"), "w").write(B21_TOP)
        for k, v in g.notes.most_common(): print(f"{v:5}  {k}")
        return 0
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
