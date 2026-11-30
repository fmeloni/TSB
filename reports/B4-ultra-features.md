# B4 — TSB Ultra features

Phase B4 of the plan, decisions of 29 Nov (CLAUDE.md, "Decisions for B4"). Build: `make build` →
**build/u38_spike.crt** (TSB Ultra) and **build/u38_reu.crt** (the same image as "REU-aware EasyFlash", CRT
subtype 1). All results are from VICE 3.10 unless marked otherwise; no real-hardware run yet (decision 12).

## Summary

| Item | Result |
|---|---|
| B4.1 start-up screen | rows 1, 3, 4 and colours as tests/golden/u38_boot (tests/u38_spike.py); the hardware test reads the same rows on all 8 machines [Certain, VICE] |
| B4.2 GO | GO 64 (stock C64, 38911), GO NEO (TSB Neo, code as released), GO TO unaffected, GO 51 not a mode (tests/u38_spike.py) [Certain, VICE] |
| B4.3 switch to TSB Neo keeping the program | Y: TSB Neo boots unchanged, gets the program back, READY, RUN; its code $8000-$BFFF byte-identical to the released image afterwards; the program runs once [Certain, VICE] |
| B4.4 Neo-only check + Ultra memory protection | in ROM (bank 8) and as a Python model, the same walk; **15 Neo-only / 24 Ultra** on the demo disk (+ the disk's boot loader), all 19 synthetic cases agree between ROM, model and the expectation; ?ILLEGAL ULTRA ACCESS ERROR = TSB error 46 [Certain, VICE] |
| B4.5 all demos from Ultra | **44/44 scenarios** (39 programs; 15 Neo-set programs after the automatic switch) match TSB Neo's goldens on pal-stock-stock and ntsc-stock-stock; command suite 22/22. One intended difference (old_at, below) [Certain, VICE] |
| B4.6 hardware test disk | tests/hw/ultra-hwtest.d64: 11/11 checks on all 8 matrix machines and on old NTSC, goldens per machine [Certain, VICE] |
| Decision 1 (REU) | RAM core moved to $DF20-$DFFF; REU-aware CRT built; IMG VIEWER (2 scenarios) and WRITEIMAGES2REU pass on it with an REU [Certain, VICE] |
| Decision 2 (RAM) | SCRSV/SCRLD's RAM part 325 → 96 bytes; B4's new code in bank 8, bank 1 has 316 bytes free (was 83) [Certain] |
| Decision 4 (D-2.0b) | NTSC split screen clean in Ultra (100 of 100 sampled frames); TSB Neo unchanged (not clean on NTSC) [Certain, VICE] |
| D4 | **met**: median +4.5% / worst +11.4% (tsb_flow) PAL, +4.4% / +11.3% NTSC vs TSB Neo (targets 10% / 15%) [Certain, VICE cycle counts] |
| Matrix gates | **PASS** on all 8 machines for both CRTs (after the strings.bas test fix; see "Matrix") [Certain, VICE] |

## Decision 1: REU

**Hardware limit (documented):** a real EasyFlash and an REU cannot be used at the same time. The EasyFlash's RAM
answers every read in $DF00-$DFFF, and an REU decodes the same page (its registers repeat every 32 bytes), so both
drive the bus [Likely — the bus conflict follows from both decoding the page; not measured on hardware]. TSB Ultra on a
real EasyFlash / EasyFlash 3 therefore runs without an REU; IMG VIEWER and WRITEIMAGES2REU need the Ultimate family.

**Ultimate family:** the CRT header field at $1A ("hardware subtype", CRT version 1.01) with value 1 means "REU-aware
EasyFlash Cart ROM ($DF00-DF1F not used)" for the 1541 Ultimate-II+ / Ultimate 64 / C64 Ultimate
(1541u-documentation, "Hardware Sub-Types"; VICE manual 17.14.1 for the header layout) [Certain from the docs].

- TSB Ultra keeps $DF00-$DF1F free: the RAM core moved from $DF0B to **$DF20-$DFFF** (211 of 224 bytes). The KERNAL-off
  helpers k_rd/k_rmw (24 bytes, two of them written at run time) moved to always-visible RAM.
- Bytes written at run time (core_bank, t_a, t_p, jv) sit at $DF2B-$DF30 = REU mirror offsets $0B-$10, which are
  unused REU registers. Two layout pads keep the byte $DF off the command-register mirrors $DF81/$DFA1/$DFE1;
  tools/u38crt.py refuses a core that would start a DMA when the launcher copies it.
- **build/u38_reu.crt** = the same image with header version 1.01 and subtype 1 (`u38crt.py --subtype 1`). The
  normal CRT keeps subtype 0.
- VICE test (EasyFlash + 512K REU, the REU-aware CRT): img_viewer_koala, img_viewer_artstudio and writeimages2reu
  match TSB Neo's goldens [Certain, VICE]. VICE does not model subtype 1 as far as seen (EasyFlash RAM still answers
  at $DF00-$DF1F there) [Likely], so this shows that Ultra no longer uses that area, not how an Ultimate behaves. Real
  Ultimate hardware: pending.

## Decision 2: always-visible RAM

- SCRSV/SCRLD: only its byte loops run from RAM now (part S: ss1-ss5, distr, the bitmap loop with port $34; 96
  bytes). Its parameter code (chkstate, the SCRLD/SCRSV headers, RESTORE, intro, DEF, chkfchlen, scrrest) is flash,
  as more address ranges of part D (bank 4). The four bytes TSB Neo patches there are RAM variables (u38_skipslo/shi,
  u38_vramhi, u38_bmphi). The generator now allows a part to have several address ranges (chained `!pseudopc`).
- Freed: 225 bytes of $C750-$C9CE, used by the 21 bytes of decision 1 (the k_* helpers) and B4's RAM code (POKE/SYS
  fast path, the Ultra memory check, LOAD's variables). Free now: 56 bytes ($C997-$C9CE). Ultra memory's 64-byte block
  copy reserve (decision 8) is kept.
- Bank use (bytes free below the common block): bank 1 316, bank 2 2595, bank 3 1356, bank 4 3532, bank 5 2128,
  bank 6 3061, bank 7 2869, **bank 8 348** (B4 code + tables), bank 9 4336.

## D-2.0b: TSB.HSG split screen on NTSC

`tests/u38_hsg_split.py` runs `£IS,10,20:£I1` (text blue, graphics red) and reads VICE's display buffer after many
IRQs (1-3 apart, so the sync loop's jitter shows); every line of the 320x200 window must be one colour and graphics
exactly on the expected lines.

| | PAL | NTSC |
|---|---|---|
| TSB Neo (`ldx #$1b`) | clean, graphics on lines 79-158 | **not clean**: line 79 switches at x = 300/308/316, line 159 at x = 318 (all samples) |
| TSB Ultra | as TSB Neo (unchanged) | `ldx #$1c` (one loop step = 5 cycles more): **clean** in 100/100 samples, graphics on lines 80-159 |

The NTSC band is one line lower than PAL's: no delay value reproduces PAL's line 79 on NTSC (with an earlier switch
line 79 shows bitmap mode with the text row's colours) [Certain, VICE sweep $10-$1F]. Ultra patches the count after
GRAPHICS loads TSB.HSG when $02A6 = 0 and the bytes there are `ldx #$1b`; TSB Neo is unchanged. My B3 note "a 2-byte
patch cannot fix it" was wrong: one count step is enough, because the error sits close to the border.
Old NTSC (6567R56A, 64 cycles/line, optional): neither value is clean (Neo 26/60, Ultra 17/60 samples with a mixed
line); fixing it needs the raster-line probe of the hardware test, left until Fafa says what his NTSC machine is.

## B4.3: switch to TSB Neo keeping the program

On Y Ultra writes a record into EasyFlash RAM ($DF3A = $4E, first line link, program end (VARTAB), RUN flag; REU
mirror offsets $1A-$1F, kept by a reset) and resets with ROML bank 4 in 8K mode. ROML bank 4 holds the v0.1
launcher assembled with `NEO_KEEP` (additions/easyflash/ef_launcher.a; the v0.1 CRT stays byte-identical, tests/ef_tsbultra.py):

1. the same start as a plain GO NEO (CIA/RAM/VIC init, colours, "Please wait"), TSB Neo's image copied from ROML 0-2;
2. after the copy, TSB Neo's COLD gets a jump at its last step (`dscbmout`, after NEW) to a relink routine in the tape
   buffer, which puts TSB Neo's three bytes back, restores the program's link and end pointers, points the text
   pointer at the program's end (so COLD's NEWSTT ends in READY instead of running the program from $0801), queues
   RUN + RETURN in the keyboard buffer (only after a RUN; a LOAD in direct mode switches without RUN) and continues
   COLD. TSB Neo then runs unchanged.

Found on the way [Certain, VICE]: TSB Neo's PRINT USING rounding reads bytes past FOUT's number string at $0100, where
the launcher's copy loop was left. A first version of the keep launcher moved those bytes and TSBDEMO's PRINT USING
page printed 0,0176 for π/180 instead of 0,0175. The keep launcher now writes the v0.1 copy loop to $0100 as before and
runs its own loop from the tape buffer; tsbdemo_basic matches.

Too large: a flagged program over 30,719 bytes or ending at/above $8000 gets the warning without Y ("… IT IS TOO LARGE
FOR TSB NEO.") and runs in Ultra (tests/u38_b4.py, a 32,139-byte program) [Certain, VICE].

## B4.4: Neo-only check and Ultra memory protection

### Rules (decision 3a)

Implemented in additions/ultra38/b4.a and, as the same byte walk, in `tools/neodetect.py --target ultra`
(`scan_ultra`, `load_ultra`); TSB Neo's addresses come from `tools/neolabels.py` (bitmaps in flash):

- **Rule 1** (RUN): a literal anywhere in the program — decimal, $hex, %bin, also in DATA; not in strings, REM or a
  variable name; "." or "E" after the digits = not a literal — whose value is one of NEO8 (539 addresses) = TSB Neo's 527 labels in
  $8000-$9FFF plus the corpus patch points there. POKE 56,hi (or D!POKE 55,addr) exempts hi·256..$9FFF from that point on.
- **Argument rule** (RUN): the first argument of PEEK/POKE/WAIT/SYS (also D!PEEK, D!POKE, MEMPEEK) is a literal in
  PATCH_AB (the 9 corpus patch points in $A000-$BFFF), or SYS into TSB Neo's code at $C750-$C9CE / $CC00-$CFFF, or a
  POKE into $C750-$C9CE. PATCH_AB hits do not count when the program contains MEM RESERVE or a reservation is active.
  TSB Neo's labels in $A000-$BFFF do not count (SYS $A010 = mvit0 is Ultra memory).
- **LOAD** (secondary address 1, or TSB's LOAD with an address; not VERIFY, not a file at $0801): rule 2 — a JSR/JMP
  in the loaded bytes to one of TSB Neo's 468 code labels in $8000-$9FFF; or the start address in NEO8, or in PATCH_AB
  (same exemption). The start address of a ,1 file is read first through OPEN 127/CHKIN/CHRIN: the JiffyDOS fast LOAD
  does not call the STOP vector, so the KERNAL's $AE/$AF cannot be caught during the load [Certain, VICE: 934 ISTOP
  calls during a stock LOAD, none with JiffyDOS]. This costs one extra drive open per ,1 load from devices 8+.
- **Too large**: as decision 4.
- The warning: `THIS PROGRAM SEEMS TO BE WRITTEN TO RUN ONLY IN TSB NEO. START TSB NEO? (Y/N)`; too large: `… IT IS TOO
  LARGE FOR TSB NEO.` (my wording, no Y).

### Split of the demo disk (tests/detector/expected_ultra.json; was 12/27 in B1)

| Program | B4 | B1 | Reason |
|---|---|---|---|
| TSBDEMO.DMO | Neo | Neo | rule 1 $862E, $8B11, $8B12 |
| TEXT-IN-GFX.DMO | Neo | Neo | argument $B903, $B912 (PAUSE patch) |
| GRAFIKFONTS.DMO | Neo | Neo | argument $B34B (TEXT patch) |
| MAYHEM.DMO | Neo | Neo | argument $A5D7, $A5DB (SCRLD patch) |
| 4FACHZOOM.DMO | Neo | Neo | rule 1 $9519 |
| SCREENS.DMO | Neo | Neo | rule 1 $8B65, $9F22 |
| MAP.DMO | Neo | Neo | rule 1 $897E; LOAD EXT.MAP: rule 2 |
| MULTIMAP.DMO | Neo | Neo | rule 1 $897E, $99CE-$99D0 |
| BLOCKCOPY.DMO | Neo | Neo | argument $A3EC; rule 1 $87A0 |
| NEO-BLISTER 1.03 | Neo | Neo | rule 1 $897C |
| SMON | Neo | Neo | rule 1 $80DC |
| OLD-AT.TSB | Neo | Neo | rule 1 $8B18, $947D |
| **DIRSELECT.DMO** | Neo | Ultra | LOAD EXT.DIRSELECT: rule 2 (calls $8B65/$8C34/$8C3D) — the warning comes at the LOAD |
| **SOUND2.DMO** | Neo | Ultra | rule 1 $8A3F (note table, `NL=$8A3F`) |
| **EXTINSTALLER.TSB** | Neo | Ultra | rule 1 $897C, $897E, $952B (in DATA) |
| the other 24 (FONTDEMO2, DRAW, IMG VIEWER, INSERT, CENTER, DIGITS, (B)FLASH, BLINK, CURTAIN, COLORCOMBI, FADE, DESIGN3, OBLIQUE, CHECK-DETECT, SWITCHSCREEN, DO-TEST, SHOW DRIVES, WRITEIMAGES2REU, SHOWIMAGESINREU, SOUND1, MUSIC1-3, TACO) | Ultra | Ultra | no hit |
| TSB (the disk's boot loader) | system | system | rule 1 $8082; LOAD TSB.NEO |

LOAD rules over every non-BASIC file on the disk: the 4 TSB Neo parts (TSB.NEO, TSB.MEM, TSB.MON, TSB.EXT) and the 5
EXT.* extensions that call TSB Neo warn; no charset, picture, screen or EXT.LINPUT does (0 false positives) [Certain].
TSB's own overlay loads (GRAPHICS, INST, …) jump to the KERNAL's LOAD directly and never reach the check.

**Synthetic cases** (tests/detector/cases_ultra.json, 19): must not warn — LOAD"MC",8,1 + SYS 40960/40976, MEM RESERVE
2048 + POKE/MEMPEEK 41019, POKE 56,128 + data at $8000-$9FFF (also D!POKE 55), a TSB Neo label in $A000-$BFFF, SYS
$C000, numbers in names/strings/REM, floats, a plain program, a patch point with MEM RESERVE; must warn — a Neo label
in hex/decimal/binary/DATA, before POKE 56, PATCH_AB with POKE and SYS, SYS/POKE into TSB Neo's $C750 code. The 6502
detector gives the model's verdict on all 19 (tests/u38_b4.py) [Certain, VICE].

**False negatives** [Likely]: the check sees literals only. A program that computes an address into TSB Neo
(arithmetic, PEEK of a table of its own, a string turned into a number), a machine-code file loaded by a variable name
that only *reads* TSB Neo's tables (rule 2 sees only JSR/JMP), or a file loaded with a computed address that patches
TSB Neo, runs in Ultra without a warning and fails there. In this corpus all such cases are caught (DIRSELECT through
its LOAD, EXTINSTALLER through DATA). False positives: a program whose constants happen to equal one of the 539 NEO8
addresses in 32768-40959 — none in the 24 Ultra programs. The likeliest one is **32768 itself** ($8000 is a NEO8 label,
TSB Neo's start): B2's own test tests/u38/strings.bas compared `b>=32768` and got the warning at the B4 gate; the test
now writes `128*256` (literals only are read). No corpus program has a $8000 hit, so dropping $8000 from rule 1 would
not change the split — **a question for Fafa** (proposal: exempt 32768 from rule 1) [Certain for the corpus; Guessing
how often 32768 appears in other programs].

### Protection (decision 3b)

- POKE, SYS, MEMPEEK and D!POKE with an address in $A000-$BFFF beyond the reservation stop with **?ILLEGAL ULTRA
  ACCESS ERROR**, TSB error **46** (ERRN, ON ERROR, RESUME as the others; printed with two spaces before ERROR, as
  TSB Neo prints its own errors). PEEK is not checked (it reads the BASIC ROM there), machine code is not checked.
  D!POKE is my addition to the list (it is a POKE of two bytes); it checks its first byte only.
- The reservation is the first n bytes of $A000-$BFFF: `MEM RESERVE n` (0-8192, 0 ends it; B4's provisional form —
  the final keyword comes with the Ultra memory feature after the tokenizer check) or LOAD's automatic reservation (a
  load that touches $A000-$BFFF reserves up to its end). NEW and a reset end it; RUN and CLR keep it.
- **SYS into the reservation runs the RAM there** ($01 = $36: BASIC ROM out, cartridge off), so LOAD"MC",8,1 + SYS
  40960 works as the decision's test expects. On a stock C64 SYS 40960 would enter the BASIC ROM; this is my reading
  of the decision [Likely what was meant].
- POKE and SYS run through Ultra's IGONE fast path or TSB's statement hook into always-visible RAM, where the check
  is. **Cost** (cycles, tests/bench/b4, 3000 iterations, PAL; NTSC within 1%):

| loop | TSB Neo | Ultra B3 | Ultra B4 | B4 − B3 per iteration |
|---|---:|---:|---:|---:|
| `POKE 828,7` | 21,490,914 | 21,639,291 (+0.7%) | 21,554,001 (+0.3%) | −28.4 |
| `SYS 828` (RTS) | 16,802,162 | 16,893,205 (+0.5%) | 16,866,855 (+0.4%) | −8.8 |
| `A=7` (no POKE/SYS) | 9,443,460 | 9,403,112 (−0.4%) | 9,430,130 (−0.1%) | +9.0 |

  POKE and SYS got faster than in B3 (the fast path does them itself instead of BASIC's token dispatch); every other
  V2-token statement pays two compares, 8 cycles (the `NEXT` in the third loop) [Certain, VICE cycle counts].

Test program tests/u38/b4prot.bas (+ tests/u38/b4mc.a): every expected line (SYS 40960/40976 run the code, MEMPEEK
inside LOAD's reservation, ERRN 46 for POKE/SYS/MEMPEEK/D!POKE beyond it, MEM RESERVE 2048 + POKE/MEMPEEK/D!POKE,
POKE 56 + $8000 RAM without a warning, PEEK 40960 = 148 from the BASIC ROM) [Certain, VICE].

## B4.5: all demos from Ultra

The harness types LOAD and RUN as for TSB Neo; when Ultra's warning appears it answers Y and follows the run into TSB
Neo (tools/demo_capture.py). It also checks the switch against tests/detector/expected_ultra.json: a Neo-set program
must switch, an Ultra-set program must not see the warning. Result on pal-stock-stock and ntsc-stock-stock:
**44/44 scenarios** (39 programs) match TSB Neo's goldens [Certain, VICE]. The 3 B3 exceptions (DIRSELECT,
EXTINSTALLER, SOUND2) now run in TSB Neo and match; their `known` entries are gone.

Intended difference: **old_at** — OLD-AT.TSB does not clear the screen and stops with its error on TSB Neo too. After
the switch TSB Neo's start screen has no LOAD/SEARCHING/LOADING lines (the program was already in memory), so the same
error line stands higher. Golden tests/golden/ultra/old_at/01_final; colours and VIC as in TSB Neo.
check_detect_sprites (timing, B3) now accepts either result (TSB Neo's or the Ultra one): which one appears depends on
the machine and on Ultra's exact speed.

## B4.6: hardware test disk

tests/hw/ultra-hwtest.d64 (built by tests/hw/build.py from tests/hw/ultra-hwtest.bas and tests/hw/raster.a; only this
program on it, no ROM bytes). LOAD"ULTRA-HWTEST",8 and RUN right after the start-up screen.

- Machine lines: `VIDEO PAL, 312 LINES, 6569` (PAL/NTSC from $02A6; the highest raster line from a 26-byte probe in the
  tape buffer: 312 = 6569, 263 = 6567R8, 262 = 6567R56A), `KERNAL STOCK` / `KERNAL JIFFYDOS` (its name at $E47C).
- 11 checks, one PASS/FAIL line each: BASIC bytes 38911; the start-up screen's rows 1/3/4 (skipped if no longer on the
  screen); 8192 bytes of Ultra memory (no access before MEM RESERVE, 256 sampled bytes after); SYS into Ultra memory;
  ?ILLEGAL ULTRA ACCESS ERROR (7 cases: POKE, MEMPEEK, SYS, D!POKE beyond the reservation, POKE inside it, after MEM
  RESERVE 0, MEM RESERVE 9000 → ILLEGAL QUANTITY); PEEK reads the BASIC ROM; RAM under the KERNAL; TSB functions
  (EXOR, MOD, DIV, FRAC, $, %, NRM, $$, DUP, PLACE); structures (REPEAT, LOOP/EXIT IF, EXEC/PROC, ELSE); D!POKE/
  D!PEEK/MEMPEEK; HIRES PLOT/TEST. Then `SUMMARY: 11 PASS 0 FAIL` and `ALL CHECKS PASSED`.
- tests/u38_hwtest.py runs it in VICE as a user does and compares the screen with tests/golden/hwtest/<machine>.txt:
  11/11 on all 8 matrix machines and on oldntsc-stock-stock. A real C64 must show the golden of its kind.
- Not testable from BASIC (covered by the VICE tests): the RUN/LOAD warning and the switch, GO, the split screen.
- Found while writing it: TSB's RESUME NEXT goes on at the next line, not the next statement [Certain, VICE].

## D4

Re-measured at this gate (`make bench-ultra`, cycles from RUN to READY., MEMSIZ $6000 on every system):

| benchmark | Ultra vs Neo PAL | Ultra vs Neo NTSC | Neo vs stock PAL | Ultra vs stock PAL |
|---|---:|---:|---:|---:|
| tsb_flow | +11.4% | +11.3% | – | – |
| tsb_hires | +8.1% | +8.0% | – | – |
| tsb_screen | +4.5% | +4.4% | – | – |
| tsb_text | +8.1% | +8.0% | – | – |
| v2_goto | +2.9% | +2.8% | +22.1% | +25.6% |
| v2_math | +1.1% | +1.0% | +3.1% | +4.2% |
| v2_string | +1.0% | +0.9% | +7.6% | +8.6% |

**Median +4.5% / worst +11.4% (PAL), +4.4% / +11.3% (NTSC): D4 met** (median <= 10%, worst <= 15%), unchanged from B3
within 0.1% (B4's POKE/SYS path and the +8-cycle compare on other V2 statements do not show in these benchmarks);
variables after each run as in TSB Neo on all 7 [Certain, VICE].

## Matrix

`tests/matrix.sh gate` on all 8 machines (PAL/NTSC x KERNAL stock/JiffyDOS x 1541 DOS stock/JiffyDOS):

| CRT | demos | commands | core21 | Ultra tests (u38_spike, u38_ultra_ram, u38_b4, u38_hwtest) |
|---|---|---|---|---|
| build/u38_spike.crt (TSB Ultra) | 44/44 on 6 machines; 43/44 + 1 known on pal-jiffy-stock and pal-jiffy-jiffy | 22/22 on all 8 | PASS on all 8 | PASS on all 8 |
| build/TSBneo.crt (released TSB Neo) | 44/44 on 4; 43/44 + 1 known on the 4 JiffyDOS-KERNAL machines | 22/22 on 4; 20/22 + 2 known on the 4 JiffyDOS-KERNAL machines | PASS on all 8 | PASS on all 8 |

Known differences, all from before B4: show_drives (ST=-128 bus timing under the JiffyDOS KERNAL, both CRTs) and,
on TSB Neo only, MERGE without a device number under the JiffyDOS KERNAL (D-2.0a, fixed in Ultra) [Certain, VICE].

The first gate run failed the Ultra tests on all 8 machines in one place: tests/u38/strings.bas (B2's string test)
got the Neo-only warning for its literal 32768 (see the false-positive note in B4.4). After changing the test,
`tests/matrix.sh spike38` passed on all 8 machines. The Ultra tests do not depend on the CRT given to the gate, so
this rerun covers both gates. Logs: build/matrix_gate_b4_ultra.txt, build/matrix_gate_b4_neo.txt,
build/matrix_spike38_b4.txt.

## Open items and risks

1. Real hardware: EasyFlash 3 (no REU: the documented limit) and an Ultimate with the REU-aware CRT — pending (decision
   12). The hardware test disk is ready for it.
2. The reserve command is provisional (`MEM RESERVE n`); the final keyword comes with the Ultra memory feature.
3. LOAD of a ,1 file opens it twice (start address first, file 127 reserved for that; an open file 127 of the program
   is left alone, the check is then skipped). A program with CMD output active would see CLRCHN reset it [Likely rare].
4. Old NTSC split screen not clean in Ultra or Neo (needs the raster probe, once Fafa's machine is known).
5. Always-visible RAM: 56 bytes free; bank 8: 348 bytes free (the next B4-type code goes to bank 9 or 2).
6. The detector's false-negative risk (above).
7. D!POKE checks only its first byte (a D!POKE at $9FFF writes $A000 unchecked).
8. Rule 1 flags the literal 32768 ($8000, TSB Neo's start label) in any program without POKE 56: a likely false
   positive in Ultra-native programs (bit masks, `>=32768` tests). Exempting it changes nothing on the demo disk;
   decision for Fafa.

## Reproduce

    make build && make test                       # incl. tests/u38_b4.py protect, the hardware-disk build check
    make test-u38                                 # B4 tests PAL/NTSC, split screen, hardware test
    python3 tools/demo_capture.py check --crt build/u38_spike.crt -j 8    # all 44 demo scenarios from Ultra
    tests/matrix.sh gate build/u38_spike.crt      # full suites + Ultra tests on all 8 machines
    make bench-ultra                              # D4
