# B3 — TSB Ultra port: TSB Neo's code in flash

Phase B3 of the Ultra plan (decisions of 29 Nov). Branch `tsb-ultra`. Claims are marked [Certain] / [Likely] /
[Guessing]; "VICE" means measured in VICE 3.10 x64sc (true-drive 1541), not on real hardware.

## Summary

| Item | Result |
|---|---|
| Build | `make build` → `build/u38_spike.crt` (EasyFlash, name "TSB ULTRA"): TSB Neo's code in 9 ROMH banks, $C000–$CFFF data at Neo's addresses, 38,911 BASIC bytes, $A000–$BFFF free [Certain] |
| Command suite | **22/22** match TSB Neo's goldens; intended differences: COLD shows Ultra's start-up screen; MERGE fix D-2.0a (JiffyDOS) [Certain, VICE] |
| Ultra demo set (27 programs, 29 scenarios) | **26/29 scenarios (24 programs)** match Neo's goldens (one with an intended timing difference in the sprite registers, check_detect_sprites). 3 programs use TSB Neo's own code/table at $8xxx and cannot run in Ultra: DIRSELECT, EXTINSTALLER, SOUND2 → Neo-only, for the B4.4 detector [Certain] |
| D4 speed (vs TSB Neo, 7 benchmarks) | PAL median **+4.5%**, worst **+11.4%** (tsb_flow); NTSC +4.4% / +11.3%. Target ≤ 10% / ≤ 15%: **met** [Certain, VICE cycle counts] |
| Point 6 ($A000–$BFFF free) | machine code loaded with LOAD"x",8,1 to $A000 runs with SYS while TSB's IRQ work and NMIs run; POKE/MEMPEEK in $A000–$BFFF; PAL and NTSC [Certain, VICE] |
| TSB Neo | unchanged: `TSBneo/` untouched since B2, `build/tsbneo_ref.bin` = the released image; GO NEO starts it byte-identical (tests/u38_spike.py) [Certain] |
| Matrix gate on the Ultra CRT | see "Matrix" below |

## What B3 built

`tools/u38gen.py flash` rewrites TSB Neo's source (TSBneo/tsbneo.a, read-only) into the flash build; `tools/u38crt.py`
packs the CRT. Generator statistics (one run): 573 calls to helpers copied into the caller's bank, 541 calls to hot
helpers that stay in their bank, 110 dispatch-table entries as far jumps, 85 far calls, 82 ROM calls, 65 data-table
copies, 23 far jumps, 19 ROM exits, 13 ROM tail calls, 5 stack-resetting ROM calls, 5 far tail calls.

Layout [Certain]:

| Area | Content |
|---|---|
| ROMH banks 1–9 ($A000–$B7FF each) | parts A–I: Neo's $8000–$C000 code in 7 parts, Neo's $C750–$C9CF and $CC00–$CFFB code (moved out of RAM, decision 3), each with its thunks, helper copies and table copies |
| ROMH $B800–$BA48 (every bank) | common block (stubs' flash half, entries, signature $A5 $5C at $B800) |
| EasyFlash RAM $DF0B–$DFF7 | RAM core, 237 of 243 bytes ($DF00–$DF0A never touched) |
| RAM $C750–$C9CE | SCRSV/SCRLD (run with all RAM, part S), NMI entry, O1/O2 fast paths, MEMPEEK/DMA helpers, far read, Neo's code-area variables, **64 bytes reserved for Ultra memory's block copy (`u38_bcopy`, decision 8)**. Full (c7_end = $C9CF) |
| RAM $C000–$CFFF otherwise | TSB Neo's data at its addresses |
| RAM $FF40–$FFFF | CPU vectors and KERNAL-off interrupt paths |
| ROML banks 0–3, ROMH 0 | boot, start-up screen, GO 64 / GO NEO launcher, TSB Neo image for GO NEO |

Bank fill: bank 1 (part A) has **83 bytes** left below the common block; banks 2–9 have 1,390–4,624 bytes [Certain].
Flash banks 16–47 stay free for Ultra-51.

### Decision 3: Neo code moved out of $C000–$CFFF

$C750–$C9CF (part H) and $CC00–$CFFB (part I) run from flash. No corpus program PEEKs or SYSes into those two
ranges (table in reports/1.3-demo-baseline.md; $CC00 is used only as a load/MEM-screen area), so **no dead copy is
kept** [Certain for the listed accesses; the scan was by hand, Likely complete].

## B2's open items, closed

| B2 item | B3 |
|---|---|
| Copy-by-size rule, return analysis, data tables | helper closures ≤ 32 bytes (≤ 160 for B1's hot list) copied per bank, per instruction run; data tables copied from the **source** (so address tables hold flash addresses), labels per copy |
| Four "both ways" jump targets | useready, onkey1, onkey2, scd5: copied into every calling bank (`FORCE_COPY`); sintprt0: exits only through TSB's dispatch [Certain]; mve3: its rts is only reached from FCHR/FCOL (callers that jsr), INSERT jumps [Likely] (`EXIT_ONLY`). The generator now stops if a new one appears |
| $B2EA's return (PLACE) | outpos pushes a return frame into TSB state (`u38_rcback`) under the array indices it pushes for $B2EA |
| NMIs during char-ROM reads | NMI entry at $C7xx (RAM visible with CHAREN clear). Test: 40 CIA 2 NMIs at random times during MEM's charset copy, 14 land in it, the copy is correct (tests/u38/nmi_char.bas). TSB Neo **hangs** on the same program [Certain, VICE] |
| Self-modifying code, code-area variables | USE's offset, MOB's flag, PLOT's dot/stack, RENUMBER/PLACE vectors moved to RAM; SCRSV/SCRLD run in RAM ($C750) |
| Overlays | TSB.MEM: in flash (part I), NRM does not load it. TSB.EXT (INST): its three calls into Neo are patched in RAM after loading. TSB.HSG (GRAPHICS): its two jumps into Neo patched after loading (circles/boxes byte-identical to Neo). Patches only when the loaded bytes match the TSB Neo disk's file. TSB.MON calls Neo's code (tsbcols, befgraphics, onkey2): Neo-only (SMON is in the Neo set) |

Other things B3 had to fix (each found by a failing suite scenario) [Certain]:

- MEMPEEK and the REU DMA trigger switch the ROMs off around one access: RAM helpers.
- ROM text read by TSB code: TRACE reads V2's keyword table through a pointer (`u38_rd20`); RETRACE prints TSB's
  version text (flash) with far reads (`u38_strout`); TSB's own messages printed from another bank (`u38_farrd`).
- IOINIT ($FDA3, COLD and RUN/STOP-RESTORE) writes $37 to the port while flash code runs: TSB state set again after it.
- The stack-resetting ROM stub (CLR) overwrote its own frame when called with SP ≥ $F8 (COLD's start message).
- DO/ELSE/DONE: `do2` drops its caller's return (pla pla); a far-call frame is 3 bytes longer. sintprt0 now calls
  stateofdo with a plain 2-byte frame through the common block (`c_sbdo`/`c_sbret`). Multi-line ELSE inside FOR
  gave NEXT WITHOUT FOR before (WRITEIMAGES2REU).
- TSB's `jmp ($0308)` (execbef) leaves in BASIC state as Neo's `basromein` did (a hooked IGONE runs in RAM).
- Overlay names must share one page (`ldy #>names`): alignment kept.
- **REU**: the REU decodes only A0–A4, so its registers are mirrored every 32 bytes across $DF00–$DFFF. Copying the
  RAM core to $DF0B+ wrote them (command register at $DF61/$DFC1 got $A9/$85: execute on $FF00 write). HIRES then hung
  at its $FF00 clear with an REU attached. The launcher now writes the REU's power-on values after the copy;
  `u38crt.py` refuses core bytes that would start a DMA during the copy. Runtime variables are all at mirror offsets
  $0B–$1F (unused registers) [Certain, VICE].
- **User code at $A000 with $01 = $36**: the interrupt wrappers decided "cartridge on" from $01 bit 0 alone, so an IRQ
  in user code at $A000 returned into flash. `cartst` checks the common block's signature at $B800; c_irq/c_nmiret
  restore the cartridge from a tag bit. The test fails without it [Certain, VICE].

## Command suite

`python3 tools/demo_capture.py check --crt build/u38_spike.crt --scenarios tests/commands.json --golden tests/golden/commands`
→ **22/22 PASS** (pal-stock-stock) [Certain, VICE].

The harness gives Ultra CRTs TSB Neo's start state before a scenario (screen, colours, editor variables from
tests/golden/neo_boot/state.json, "Neo look"): the start-up screen is an intended difference (decision 9), nothing else.

Intended differences, each listed per scenario (`"intended"` in tests/commands.json, Ultra goldens in
tests/golden/ultra/):

| Scenario | Checkpoints | Why |
|---|---|---|
| tsb_session | 07_cold, 08_final | COLD restarts TSB Ultra with its own start-up screen (decision 9) |
| check_detect_sprites (demo) | 02_result (sprite registers only) | timing: RLOCMOB moves the sprites under interrupt control while BASIC polls the collision register; Ultra is a few percent slower, so the collision is seen at another step and the sprites stop elsewhere (X $98/Y $67 instead of $9C/$6C). Screen, colours and the rest of the VIC are as in Neo. Deterministic in VICE (3 runs), PAL and NTSC [Certain]. Only on the stock KERNAL + stock 1541 ROM machines: on the four JiffyDOS combinations Ultra's sprites stop exactly where Neo's golden has them ($9C/$6C, deterministic, 2 runs), so the entry carries `"kernal": "stock", "dos": "stock"` (new optional machine keys on `intended`, as on `known`) [Certain] |

Fixed in Ultra, Neo unchanged (decided): **D-2.0a** MERGE sets secondary address 0 before its LOAD, so `MERGE "x"`
without a device appends under the JiffyDOS KERNAL too (merge_nodev and tsb_session pass on the jiffy machines;
the scenario's KNOWN entry stays for the TSB Neo CRTs only).

## Demos

Ultra set = the 27 programs the provisional Ultra detector does not flag (tests/detector/expected_ultra38.json).
**26 of their 29 scenarios match TSB Neo's goldens** [Certain, VICE]: FONTDEMO2, DRAW, IMG VIEWER (koala, art studio;
with REU), INSERT, CENTER, DIGITS, (B)FLASH, BLINK, CURTAIN, COLORCOMBI, FADE, DESIGN3, OBLIQUE, CHECK-DETECT (2),
SWITCHSCREEN, DO-TEST, do_test_fixed, SHOW DRIVES, WRITEIMAGES2REU (with SHOWIMAGESINREU), SOUND1, MUSIC1–3, TACO.

Exceptions — programs that cannot run in Ultra, because they use TSB Neo's code or data at $8000–$9FFF (BASIC RAM
in Ultra) [Certain]:

| Program | What it uses | Found by |
|---|---|---|
| DIRSELECT.DMO | EXT.DIRSELECT (LOAD to $C000) calls $8B65 sgetvar, $8C34 sgetbytc, $8C3D sgetstr | tools/ovrefs.py on the EXT file |
| EXTINSTALLER.TSB | EXT.INST / EXT.MAP / EXT.FNSCREEN (to $CA00/$CB00) call $80D2 endsmb, $8C34, $8E2A incbasbz, … and patch $952B | tools/ovrefs.py |
| SOUND2.DMO | `NL=$8A3F` then `PEEK(NL+N)`: TSB Neo's note table frqtabl | listing (the baseline table already lists $8A3F) |

The provisional detector misses them: the address is in a variable (SOUND2) or inside a loaded machine-code file
(DIRSELECT, EXTINSTALLER). They are marked KNOWN on Ultra CRTs (tests/demos.json) and need B4.4 rules, proposed:

1. A numeric literal anywhere in the program (outside strings, hex or 5-digit decimal) that equals a Neo code/data
   label in $8000–$BFFF (not only inside PEEK/POKE/SYS) → Neo-only. Scan of all corpus listings: it hits SOUND2
   ($8A3F frqtabl), EXTINSTALLER ($897E vecmap), and otherwise only programs already in the Neo set (MAP, MULTIMAP,
   SCREENS, SMON, TSBDEMO); **no hit in the other 25 Ultra-set programs** [Certain for this corpus]. A program
   constant that happens to equal one of ~1,100 label addresses would be a false positive elsewhere [Likely rare].
2. LOAD of a file (any load address) whose bytes contain `JSR`/`JMP` to a Neo code label in $8000–$9FFF → the
   Neo-only warning (at LOAD, like decision 11 Nov point 2). Catches the EXT.* files: EXT.DIRSELECT, EXT.INST,
   EXT.MAP, EXT.FNSCREEN, EXT.VDCBASIC; EXT.LINPUT ($033C) only calls the BASIC ROM and stays Ultra.
   $A000–$BFFF targets are ambiguous (BASIC ROM vs. Neo code) and are better not counted [Likely].

With these the 39-demo split would become 15 Neo-only / 24 Ultra (instead of 12/27), to be confirmed in B4.4/B4.5.

The 12 Neo-set programs run in TSB Neo after the warning (B4); on the Ultra CRT they fail as expected and the matrix
does not run them there.

## D4: speed against TSB Neo

`make bench-ultra` (tools/u38bench.py: CIA 2 as a 32-bit cycle counter from RUN to READY., MEMSIZ $6000 on every
system; tools/u38b3table.py). Every run ends with the same variables as on TSB Neo.

**PAL**

| benchmark | TSB Neo | TSB Ultra | Ultra vs Neo | Neo vs stock | Ultra vs stock |
|---|---:|---:|---:|---:|---:|
| tsb_flow | 22,293,501 | 24,826,487 | +11.4% | – | – |
| tsb_hires | 42,611,534 | 46,073,569 | +8.1% | – | – |
| tsb_screen | 9,268,717 | 9,682,568 | +4.5% | – | – |
| tsb_text | 9,472,832 | 10,233,795 | +8.0% | – | – |
| v2_goto | 19,679,032 | 20,215,386 | +2.7% | +22.1% | +25.4% |
| v2_math | 21,856,906 | 22,086,014 | +1.0% | +3.1% | +4.2% |
| v2_string | 10,402,625 | 10,496,534 | +0.9% | +7.6% | +8.5% |

Median **+4.5%** (target ≤ 10%), worst **+11.4%** (tsb_flow; target ≤ 15%): **met** [Certain, VICE].

**NTSC**: tsb_flow +11.3%, tsb_hires +8.0%, tsb_screen +4.4%, tsb_text +8.0%, v2_goto +2.7%, v2_math +1.0%,
v2_string +0.9%; median **+4.4%**, worst **+11.3%**: **met**. Stock C64 comparison as on PAL (Ultra +25.4/+4.1/+8.5%).

O1 (IEVAL fast path), O2 (IGONE fast path) and O3 (pspeibe without port save) are in. tsb_flow (DO/LOOP, PROC,
IF..ELSE) is the worst case: per run 17,203 ROM calls, 1,803 far jumps, 1,800 IEVAL entries [Certain, event counts].
The B4 gate measures again (decision 2).

## Point 6: $A000–$BFFF stays free

`tests/u38_ultra_ram.py` (`make test` PAL, `make test-u38` PAL+NTSC, matrix spike38): tests/u38/a000.a is assembled
(ACME) to a PRG at $A000 and written to a fresh disk; tests/u38/a000.bas loads it with LOAD"A000",8,1 inside the
program, calls it through a stub at $033C ($01=$36, cartridge off) with FLASH running (TSB's IRQ work), while the
code re-arms CIA 2 timer NMIs (through TSB Neo's NMI handler). Then POKE into $B000–$B0FF/$BFFF and MEMPEEK back.
Result: the code finished (512 rounds, $A1FF=$5A), its bytes unchanged, 213 IRQs and 32 NMIs taken in it with the
cartridge off, POKE/MEMPEEK sum 32640, MEMSIZ still $A000 (38,911 bytes) — PAL and NTSC [Certain, VICE].
Without `cartst` the same test fails (the code does not finish) [Certain].

Ultra memory (decision 8) is not blocked: $A000–$BFFF untouched by TSB, 64 bytes reserved at `u38_bcopy`
($C98A–$C9C9), the start-up screen's row 4 is computed from `u38_umem_lo/hi` (8192 until the feature exists).

## Matrix

`tests/matrix.sh gate build/u38_spike.crt`: for an Ultra CRT the demo suite runs the Ultra set only; spike38 runs
tests/u38_spike.py and tests/u38_ultra_ram.py.

**Gate result: PASS on all 8 machines** (third run, after the D-2.0a MERGE fix and the machine keys on
check_detect_sprites' `intended` entry) [Certain, VICE]:

| machine | Ultra demo set | commands | core21 | u38_spike + u38_ultra_ram |
|---|---|---|---|---|
| pal-stock-stock, ntsc-stock-stock | 26/29, 3 known | 22/22 | PASS | PASS |
| pal-stock-jiffy, ntsc-stock-jiffy | 26/29, 3 known | 22/22 | PASS | PASS |
| pal-jiffy-stock, ntsc-jiffy-stock, pal-jiffy-jiffy | 25/29, 4 known | 22/22 | PASS | PASS |
| ntsc-jiffy-jiffy | 26/29, 3 known | 22/22 | PASS | PASS |

The 3 known on every machine are the Neo-only programs DIRSELECT, EXTINSTALLER, SOUND2 (above). The 4th, on three
JiffyDOS-KERNAL machines, is show_drives: its existing `known` entry from reports/2.0-machine-matrix.md (timing-fragile
ST test, the same on TSB Neo) [Certain].

The earlier runs, and what changed:
1. First gate: check_detect_sprites failed on the stock machines (timing, now `intended`); merge_nodev timed out on the
   4 JiffyDOS-KERNAL machines (Neo's MERGE bug, now fixed in Ultra per D-2.0a).
2. Second gate: commands 22/22 everywhere; check_detect_sprites failed on the 6 JiffyDOS machines, where Ultra
   matches Neo's original golden, not the Ultra one. The `intended` entry is now limited to kernal=stock, dos=stock.

Neo unchanged: `tests/matrix.sh change build/TSBneo.crt` PASS (44/44 demos and 22/22 commands on pal/ntsc-stock-stock;
subsets on the other 6 with their existing known entries) [Certain]. The D4 benchmarks were rerun after the MERGE fix:
the same figures to the cycle percentage as the table above (PAL +4.5% / +11.4%, NTSC +4.4% / +11.3%).

## Open items and risks

1. (Settled 26 Dec: Ultra does not support an REU, reports/B4-ultra-features.md.) **REU on real hardware** [Likely a problem]: the REU's registers are mirrored across all of $DF00–$DFFF, and
   Ultra's RAM core runs code from EasyFlash RAM at $DF0B–$DFF7. VICE gives reads to the EasyFlash RAM; on a real
   machine both devices may drive the bus on those reads (bus conflict), which would make the core unusable with an
   REU attached (IMG VIEWER, WRITEIMAGES2REU need one). How the Ultimate 64 / 1541 Ultimate REU decodes $DF00–$DFFF
   is not known here [Guessing]. To check on Fafa's hardware (B3 decision 12) before B4; fallback: move the RAM core
   out of $DFxx (needs ~240 bytes of always-visible RAM).
2. **Bank 1 is nearly full** (83 bytes): B4's GO/detector code should go to another bank.
3. **Always-visible RAM is full** ($DF core 237/243, $C750–$C9CE used to the byte). More RAM: move SCRSV/SCRLD's
   parameter code (most of the 325-byte part S) to flash and keep only its copy loop in RAM [Likely ~250 bytes].
4. **D-2.0b** (TSB.HSG split-screen delay on NTSC): not done. The delay loop's step is 5 cycles (40 pixels), the NTSC
   error is ~12 pixels, so a 2-byte patch cannot fix it; it needs a few more bytes of code in HSG's loop [Likely].
   Patch point known: TSB.HSG $79AE `ldx #$1b`.
5. mve3 kept as a far jump on a [Likely] analysis (EXIT_ONLY).
6. Real-hardware run of build/u38_spike.crt still pending (decision 12).

## Reproduce

    make build && make test                  # incl. u38_spike --quick, u38_ultra_ram
    python3 tools/demo_capture.py check --crt build/u38_spike.crt --scenarios tests/commands.json --golden tests/golden/commands -j 8
    tests/matrix.sh gate build/u38_spike.crt # ~60 min
    make bench-ultra                         # D4 table, ~10 min
    python3 tests/u38_spike.py --video pal   # full spike tests incl. NMI/char ROM

Debug tools added in B3: tools/runbas.py (run a .bas, print the screen), tools/hang38.py (PC histogram with bank),
tools/where38.py (bank + pseudo address → source line), tools/ovrefs.py (an overlay's references into Neo),
tools/dis65.py (tiny disassembler).
