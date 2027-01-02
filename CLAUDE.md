# TSB Ultra — project notes for Claude

Goal: Tuned Simons' BASIC (TSBneo 2.60.228) on a C64 cartridge with 54–60K BASIC bytes free,
while old Simons' BASIC programs keep working. Owner: Fafa. Branch: `tsb-ultra`.

Plan and decisions: "TSB Ultra — Alternatives Analysis & Project Plan"
https://claude.ai/artifact/VhxLiJE5gbeRPxeFnX2dJK (phases 0–7, gates G0–G7, task tracker).
Decided D1 (10 Nov): TSB Neo 2.60.228 is the reference. "100% compatible" = behaves exactly like
TSB Neo, and every program on corpus/tsbneo_260228.d64 runs flawlessly. No original Simons' BASIC
is used; the Classic Simons slot is dropped.

## Direction change (Fafa, 12 Nov; amended 12 Nov) — build Ultra first
- **Ultra** is built first: BASIC keeps the C64's own layout ($0801–$9FFF, **38,911 bytes free**, the C64's BASIC
  ROM unmodified); TSB runs from flash, switched in only while TSB code runs; Neo's $C000–$CFFF layout stays. No
  patched BASIC (D3's licensing question goes away). Speed is unmeasured: phase B1 measures it, B2 is its go/no-go.
  Design report: reports/B1-ultra38-design.md (with a section "Path to Ultra-51").
- **Ultra-51 = later goal, not shelved**: it comes later as another mode in the same cartridge. Keep additions/ultra/
  (the 2.1 core) building and its tests passing. Ultra leaves flash banks free for it, makes the mode switch generic
  (GO 64 and GO NEO now; an Ultra-51 keyword later, name to be decided and checked against the tokenizer-collision
  rules), and keeps the Neo-only detector able to hold rules for more than one target.
- Commands (confirmed): GO 64 = cartridge off, stock C64 (38911). GO NEO = reset into stock TSB Neo 2.60.228,
  byte-identical (30719). GO TO still works (GO acts only before 64 or NEO). The Neo-only warning's Y still switches
  to Neo, keeping the program, and RUNs it.
- Start-up screen (12 Nov; amended 29 Nov, see decision 9 below): border 6, background 6, text 15; rows as on the
  stock C64 screen (banner row 1, bytes row 3, READY. below). Row 1 `     *** COMMODORE 64 TSB ULTRA ***` (5 leading spaces); row 3
  ` 64K RAM SYSTEM 38911 BASIC BYTES FREE` (1 leading space, ONE space after SYSTEM, unlike the stock two: Fafa's
  spec, keep it unless he says otherwise). The number is MEMSIZ − TXTTAB computed at boot, never a constant. Golden
  for this screen, plus a pixel check at the final gate.
- Decided (Fafa, 12 Nov, after B1): layout H = all TSB code in 8K ROMH windows at $A000 with $01=$36 + EasyFlash 16K
  ($8000-$9FFF RAM, KERNAL and I/O visible); BASIC ROM calls through a cartridge-off RAM stub. Ultra detector
  12 Neo-only / 27 Ultra accepted provisionally (confirm in B4.5). Flash banks 16-47 reserved for Ultra-51.
  D4: decided 29 Nov (below).
- B2 (reports/B2-spike.md): measured layout H (B2.1 speed spike) +3.6..+18.4% over Neo, V2 math/strings/GOSUB
  +6.8/+15.1/+35.5% over a stock C64 (Neo alone +3.1/+7.6/+22.1). B1's model was optimistic: its cycles per IRQ were
  the video frame (19656) instead of the KERNAL's CIA timer (16422 PAL, 17046 NTSC), the real stubs cost
  entry 34 / exit 47 / ROM call 110 / far call 100 / far jump 46 cycles, and B1 missed TSB's own ROM-call helper,
  tail calls, the IRQ wrapper and function trampolines. B2.2 flash spike build/u38_spike.crt runs all of Neo's code from
  six ROMH banks, the subset byte-identical to Neo; open porting items listed in the report. B4.4 too-large rule:
  a Neo-only program > 30,719 bytes (or ending at/above $8000) cannot switch to Neo: warning says too large for TSB
  Neo, no Y, runs in Ultra (decided 29 Nov, decision 4).
- **Decisions (Fafa, 29 Nov), after B2:**
  1. Naming: the former "Ultra-38" is simply **TSB Ultra** ("Ultra") in CLAUDE.md, reports, the CRT name and all
     user-visible text. "Ultra-51" stays the name of the later goal. No patched BASIC for Ultra. (Internal file and
     tool names u38*/ultra38 stay.)
  2. G-B2 accepted. **D4 decided: slowdown measured against TSB Neo; target median <= 10% and worst case <= 15% over
     the 7 benchmarks** (fallback <= 20% for the DIV/MOD-type worst case if 15% proves unreachable), measured again
     at the B4 gate. Stock-C64 figures are still reported. B3 includes O1, O2 and O3 (reports/B2-spike.md).
  3. Free always-visible RAM for O1-O3 by moving Neo's $C750-$C9CE code (and any other Neo code kept in $C000-$CFFF
     RAM that only Neo-only programs touch) into flash. Neo's data in $C000-$CFFF stays at its addresses. A dead copy
     stays only where a corpus program PEEKs it; list each case.
  4. Too-large rule (B4.4): a Neo-only program larger than 30,719 bytes, or ending at or above $8000, gets the warning
     without Y and runs in Ultra.
  5. D-2.0b decided: Ultra corrects the TSB.HSG split-screen delay on NTSC; Neo unchanged.
  6. **$A000-$BFFF RAM (under the BASIC ROM) stays free**; BASIC memory stays 38,911. B3 must not use it. B3 test:
     machine code loaded with LOAD"x",8,1 to $A000 and run with SYS while IRQs, NMIs and TSB's IRQ work run; POKE into
     $A000-$BFFF and MEMPEEK back.
  7. Detector (B4.4), transparent, no marker in programs: Neo programs cannot have used $8000-$BFFF as free RAM (Neo's
     code is there). The ultra target flags only accesses to Neo's actual code/data addresses (patch points, entry
     points, tables from reports/1.3-demo-baseline.md and the Neo inventory labels), not the whole range.
     LOAD"x",8,1 into $8000-$BFFF warns only for known Neo patch files or load addresses hitting Neo code labels;
     anything else there is Ultra memory. Report the new 39-demo split (vs 12/27), synthetic Ultra-native cases that
     must not warn (machine code at $A000, POKE tables, data at $8000-$9FFF after POKE 56), and the false-negative risk.
  8. Planned feature **"Ultra memory"** (a phase after B4; B3 must not block it). The 8K at $A000-$BFFF holds only:
     "& variables" (A&, A%&, A$&, arrays A&(n)) stored through TSB's statement/operand hooks without patching BASIC
     ('@' is unusable: TSB's tokenizer takes it as DESIGN; '!' clashes with X!/D!); an optional machine-code reserve
     command (RESERVEMEM n or a name passing the tokenizer check: first n bytes from $A000, clears & variables, lasts
     until reset/next reserve, 0 releases; NEW keeps it: decision of 30 Nov below); LOAD"x",8,1 into $A000-$BFFF moves the reserve boundary or errors if
     & variables are there; "?OUT OF ULTRA MEMORY ERROR" with its own error number (ON ERROR/ERRN); a FRE form for free
     Ultra memory. First version: assignment, expressions, arrays, cleared by CLR/RUN/NEW; INPUT/READ/GET into
     & variables later; FOR variables and DEF FN parameters not supported (clear error). **B3 reserves about 64 bytes
     of always-visible RAM** (from the space freed in point 3) for its future block-copy helper.
  9. **Start-up screen, amended**: border 6, background 6, text 15. Row 1 `     *** COMMODORE 64 TSB ULTRA ***`
     (5 leading spaces); row 3 ` 64K RAM SYSTEM 38911 BASIC BYTES FREE` (1 leading space); row 4
     `      8192 ULTRA MEMORY BYTES FREE` (6 leading spaces); READY. on row 6. Both numbers computed at boot: row 3 =
     MEMSIZ - TXTTAB; row 4 = free Ultra memory ($A000-$BFFF less allocator overhead; until the feature exists, the
     computed size of the free $A000-$BFFF area). tests/golden/u38_boot follows it.
  10. Product wording: "38,911 bytes for your BASIC program plus 8K of Ultra memory for variables". Never "46K for
     BASIC".
  11. Ultra-51 unchanged as the later goal. Also an option to evaluate with it: "U1 / 47,103 bytes (BASIC to $BFFF,
     Neo's $C000 layout kept)".
  12. Real-hardware test of build/u38_spike.crt: pending Fafa's EasyFlash 3; B3 goes ahead meanwhile. Old-NTSC
     (6567R56A) stays optional (Fafa's NTSC breadbin has the 6567R8, 1 Jan 2027).
- B3 (done, reports/B3-port.md): build/u38_spike.crt = TSB Ultra (9 ROMH banks). Commands 22/22 (COLD's start-up
  screen intended), Ultra demo set 26/29 scenarios; DIRSELECT, EXTINSTALLER, SOUND2 use Neo's code/table at $8xxx
  (Neo-only, B4.4 rules proposed in the report). D4 met: median +4.5% / worst +11.4% (PAL), +4.4% / +11.3% (NTSC).
  Matrix gate PASS on all 8 machines. Open then: D-2.0b, bank 1 and always-visible RAM full.
- **B3 accepted (Fafa, 29 Nov)**, incl. check_detect_sprites' timing difference (stock KERNAL/DOS only) as intended.
- **Decisions for B4 (Fafa, 29 Nov):**
  1. REU: a real EasyFlash and an REU cannot be used together (both answer in $DF00-$DFFF): documented hardware
     limit. RAM core moved to $DF20 (stays there). (The REU-aware CRT variant planned here was dropped on 26 Dec, below.)
  2. RAM: move SCRSV/SCRLD's parameter code to flash, keep only its copy loop in RAM; the 21 bytes of point 1 come
     from there. Bank 1 is nearly full: B4's new code (GO table, detector, Neo switch, Ultra memory protection) goes
     in other banks.
  3. B4.4 detector + Ultra memory protection.
     a) Neo-only check at RUN and LOAD"x",8,1 (offers the switch to Neo): N1-N4/N6 and LOAD,8,1 in $8000-$BFFF
        narrowed to Neo's actual addresses (corpus patch points, entry points, tables); rule 2 = a loaded file whose
        code JSRs/JMPs into Neo code labels in $8000-$9FFF; rule 1 ONLY for $8000-$9FFF (a literal equal to a Neo
        label there) with the POKE 56 exemption; in $A000-$BFFF flag only the known corpus patch points, and not even
        those if the program contains the reserve command or a reservation is active; too-large rule as decision 4.
     b) Run-time protection (new): POKE, SYS, MEMPEEK or LOAD"x",8,1 with an address in $A000-$BFFF outside the
        reserved part (reserve command, or the automatic reservation made by LOAD"x",8,1) stops with
        **"?ILLEGAL ULTRA ACCESS ERROR"** (own error number for ON ERROR/ERRN). PEEK not checked (reads the BASIC ROM
        there); machine code not checked. Measure the cost on POKE/SYS.
     Must NOT warn/error: LOAD"MC",8,1 to $A000 then SYS 40960 or SYS 40976 ($A010 = Neo label mvit0); reserve 2048
     then POKE/MEMPEEK 41019; data at $8000-$9FFF after POKE 56. Must error: POKE 41019,1 with no reservation; SYS
     40976 with no reservation and nothing loaded there. All are test cases. Report the final split (expected
     15 Neo-only / 24 Ultra) with the reason per program. The reserve command belongs to the Ultra memory feature
     (after B4); B4 does the reservation state, LOAD's automatic reservation and the check, plus a minimal reserve
     command if the tests need it (final keyword after the tokenizer-collision check).
  4. D-2.0b: implement the TSB.HSG NTSC split-screen correction in Ultra (patch point $79AE; Neo unchanged), with a
     picture-based check on PAL and NTSC.
  B4 tasks: B4.1 boot/start-up screen (3 rows + colours vs golden); B4.2 GO table (GO 64, GO NEO, GO TO unaffected);
  B4.3 switch to Neo keeping the program (Y), RUN it in Neo; B4.4 as above; B4.5 all 39 demos from Ultra (24 direct
  with Neo's goldens, 15 after the automatic switch to Neo) + full command suite; B4.6 tests/hw/ultra-hwtest.d64, a
  self-checking BASIC program for real hardware (one PASS/FAIL line per check + summary; machine identification
  first: PAL/NTSC from $02A6, highest raster line for the 6567R56A, stock/JiffyDOS KERNAL; checks 38911/8192, a
  sample of B3 commands, every B4 feature testable from BASIC), also run by the VICE harness on all 8 machines with
  its output as a golden; no ROM bytes on the disk. Then D4 benchmarks (gate), matrix gate on the Ultra CRT and on
  Neo's CRT, reports/B4-ultra-features.md, commit, push to the fork, STOP.
- B4 (reports/B4-ultra-features.md): build/u38_spike.crt = TSB Ultra with GO, the Neo-only check at RUN/LOAD, the switch
  to TSB Neo keeping the program, Ultra memory protection.
  Detector split 15 Neo-only / 24 Ultra (tests/detector/expected_ultra.json). Demos 44/44 from Ultra, commands 22/22,
  D4 met (median +4.5% / worst +11.4% PAL), matrix gate PASS on all 8 for both CRTs (first B4 gate, 29 Nov).
- **B4 reviewed (Fafa, 30 Nov). Decisions:**
  1. **Neo-only check: pending, future release.** Removed from the production cartridge: the check at RUN, the Neo-only
     part of LOAD's check (rule 2, the start-address test and its extra file open), the too-large rule and the switch to
     TSB Neo keeping the program (ROML bank 4's keep launcher). Their sources (b4.a, u38gen.py, u38crt.py), the Python
     model (tools/neodetect.py --target ultra) and their tests stay behind the build flag **U38_NEOCHECK** (OFF by
     default; `U38_NEOCHECK=1 make -B build`, and the same variable for the harness and tests/u38_b4.py). Kept:
     LOAD's automatic reservation, from the END address after the load ($AE/$AF; the KERNAL keeps no start address:
     a file ending above $C000 reserves nothing), not on VERIFY ($93).
  2. Ultra memory protection unchanged (error 46; POKE/SYS/MEMPEEK/D!POKE; reservation by MEM RESERVE or LOAD,8,1;
     PEEK and machine code not checked). D!POKE checks both bytes (addr and addr+1).
  3. SYS into Ultra memory runs with $01=$36 (accepted): machine code in Ultra memory can call the KERNAL but not BASIC
     ROM routines ($A000-$BFFF is RAM while it runs). User notes: additions/ultra38/user-notes.md. Open item for the
     Ultra memory phase: a BASIC-ROM call helper, RAM budget permitting.
  4. Accepted: MEM RESERVE as provisional keyword (final keyword after the tokenizer-collision check, Ultra memory
     phase); check_detect_sprites accepting either result.
  5. corpus/*.d64 git-ignored; README says where tsbneo_260228.d64 comes from (tsbneo.d64 in godot64.de's tsb.zip).
  6. **B5 documentation note:** the user manual gets the Ultra memory map, the use of Ultra memory, the reserve command,
     and the rule "Programs written for TSB Neo that use its internal addresses need TSB Neo: type GO NEO, then load
     them again."
  Tests: the 24 Ultra programs run in Ultra against TSB Neo's goldens; the 15 Neo-set programs run on TSB Neo only
  (SKIP "needs TSB Neo" on Ultra CRTs, tools/demo_capture.py). tests/u38/strings.bas keeps b>=32768.
  **Decision (Fafa, 30 Nov, after the gate): NEW keeps the Ultra memory reservation** (from MEM RESERVE or from
  LOAD"x",8,1); only MEM RESERVE 0 or a reset ends it; RUN, CLR and loading a BASIC program keep it too. LOAD only grows
  it (a file ending lower leaves it). Replaces "until NEW" in decision 8 of 29 Nov. Without U38_NEOCHECK there was no
  ipr3 (RUN/NEW/CLR) hook at all (since 1 Jan 2027: RUN's vector repair, below).
  Gate after the review (30 Nov): matrix gate PASS on all 8 for both CRTs (Ultra: 26/26 demos + 18 needs TSB Neo,
  commands 22/22), D4 unchanged (+4.5% / +11.4% PAL). Freed by the removal: 3616 bytes in bank 8, 10 in always-visible RAM.
- **Real hardware, first run (Fafa, 13 Dec)**: Ultra boots and passes hardware test 1.1 (10 pass, start-up screen skipped
  as designed) on the SixtyClone, Kawari PAL, JiffyDOS KERNAL, Kung Fu Flash. JiffyDOS wedge commands do nothing under
  Ultra (as under Neo) and break nothing; JiffyDOS fast loading works. C64 Ultimate: 26 Dec below. EasyFlash 3: pending. NTSC: 1 Jan 2027 below.
- **Decisions (Fafa, 13 Dec), Ultra only, TSB Neo unchanged:**
  1. Every reset of a machine running Ultra returns to Ultra's look (border 6, background 6, text 15): power-on, reset
     button, SYS 64738, COLD, RUN/STOP+RESTORE.
  2. Normal operation uses the lower/upper-case set ("ready."), at power-on and after every reset of point 1; the three
     start-screen rows keep their capitals (shifted letters).
  3. C= + SHIFT locked (CHR$(8)) at power-on and after every reset of point 1.
  4. RUN/STOP+RESTORE applies 1-3 in sbrk; the rest of sbrk's work stays (tsbcols returns A = 0, sbrk relies on it).
  Done (reports/B4-ultra-features.md, section "13 Dec"): tests/u38_reset.py (12 paths; in make test and spike38), hardware
  test disk 1.2. Facts: SYS 64738 used to leave Ultra for a stock C64 (cartridge off in BASIC state); f_sys now checks
  for $FCE2. Machine code jumping to $FCE2 itself still gives a stock C64. 31 bytes of always-visible RAM left.
  Gate: make test, matrix gate and spike38 PASS on all 8 machines (Ultra CRT; Neo's unchanged, not run).
  `%*` gives ?NO PROC ERROR because TSB replaces JiffyDOS's hooks ($0300, $0304) and reads it as EXEC without EXEC.
- **Real hardware, Commodore 64 Ultimate (Fafa, 26 Dec)**: Commodore's machine, firmware 1.2.1, PAL, stock KERNAL, REU 512 KB
  enabled, "Cartridge Preference: Auto", the former REU-aware CRT (same flash contents as build/u38_spike.crt). Boot,
  hardware test 1.2 (11 pass, 0 fail; 312 lines, 6569), RUN/STOP+RESTORE and SYS 64738 correct. **REU under Ultra: no
  transfers** (tsb_reu.bas wrong; a raw stash/fetch through $DF01 restores nothing, but works with no cartridge): the
  C64U does not give Ultra and the REU I/O2 at the same time.
- **Decision (Fafa, 26 Dec): Ultra does not support an REU.** One expansion port; an EasyFlash fills all of $DF00-$DFFF.
  No REU-aware CRT any more (`u38crt.py --subtype` stays, unused); the RAM core stays at $DF20. REU scenarios
  (img_viewer_koala, img_viewer_artstudio, writeimages2reu, tsb_reu) are SKIP "needs REU: TSB Neo from disk" on Ultra
  CRTs and still run on build/TSBneo.crt. Recommended path: TSB Neo loaded from its disk, no cartridge, REU attached;
  tests/neo_disk_reu.sh (`make test-neo-disk`, ~3 min; demo_capture.py `--disk-boot`) checks it on all 8 machines
  against Neo's goldens. reports/B4-ultra-features.md, section "26 Dec".
- **Real hardware, 80s NTSC breadbin (Fafa, 1 Jan 2027)**: 6567R8, stock KERNAL, Kung Fu Flash, SD2IEC. Boot correct, hardware
  test 1.2: NTSC, 263 lines, 10 pass, 0 fail (start-up screen skipped), RUN/STOP+RESTORE and SYS 64738 correct. After the SD2IEC
  browser FB64 exits: stock look, RESTORE gives the stock screen, TSB commands still work.
- **Decision (Fafa, 1 Jan 2027), Ultra only, TSB Neo unchanged: Ultra repairs itself.** At ready. (sloop) and at RUN (ipr3) each
  of TSB's five KERNAL vectors ($0314 IRQ, $0316 BRK, $0318 NMI, $0330 LOAD, $0332 SAVE) that holds its ROM default ($FD30
  table) is reinstalled; any other value stays; if one was repaired, Ultra's look comes back (no clearing). Bank 8,
  0 bytes of always-visible RAM, 398/423 cycles per ready./RUN. tests/u38_repair.py (make test, spike38; `--neo` records Neo).
  Follow-up (Fafa, same day): **$0314 is set at every ready. whatever it holds, exactly as TSB Neo** (sloop; not at RUN), so a
  program's IRQ handler ends at ready.; the other four keep the ROM-default rule. The look comes back ONLY when one of the
  five held its ROM default; the plain $0314 store never triggers it (user colours stay). u38_vecfix must run before
  sloop's store to $0314. Why Neo's rule matters: TSB.HSG's split screen (\I) chains to $0314 and would chain to itself.
  Limit: after a reset of $0300-$030B only the reset button brings Ultra back; SYS 64738 gives a stock C64 (Ultra cannot
  see that SYS). reports/B4-ultra-features.md, "1 Jan 2027".
- **Retest on the NTSC breadbin (Fafa, 2 Jan 2027, build a7daf92)**: boot, FB64 exit repair, RUN/STOP+RESTORE, SYS 64738, hardware test
  1.2 (10/10) pass; TSB.HSG split screen stable in Ultra, flickers in TSB Neo: **D-2.0b confirmed on real NTSC hardware**.
  Defect fixed: "ready." after FB64 was in colour 14. The vector check now **also runs in the $0300 handler** (serrout, before
  READY. or an error message; not when ON ERROR goes on with the program); same rules, $0314 set unconditionally only in
  sloop. 418 cycles, 0 bytes of always-visible RAM. STOP/BREAK prints without $0300: its "ready." stays colour 14 after a
  RESTOR + CINT. Pending on hardware: "ready." after FB64 with the fix. reports/B4-ultra-features.md, "2 Jan 2027".
- The "Decided design (10 Nov)" below describes Ultra-51; where it says 51,199 / $0801–$CFFF it is superseded for
  Ultra.

## Decided design (10 Nov) — what we are building (Ultra-51, now the later goal)
1. At power-on the cartridge runs **TSB Ultra in U2+ mode**, no menu. BASIC workspace $0801–$CFFF =
   **51,199 bytes free**. Hi-res colour data and the MEM screen live in the RAM under the I/O chips
   ($D000–$DFFF), so the figure holds with HIRES, MULTI or MEM on. TSB's code runs from flash.
2. **GO 64**: switches the cartridge off, restarts as a stock C64 (38911 BASIC BYTES FREE).
3. **GO NEO**: restarts in classic TSB Neo 2.60.228 (30719 BASIC BYTES FREE), byte-for-byte unchanged.
   GO is a V2 keyword (GO TO is legal), so the new GO acts only when followed by 64 or NEO; GO TO 100 still works.
   Neo has no GO ULTRA (decided): the reset button returns to Ultra (the cartridge reactivates on reset).
4. At **RUN**, a program that looks Neo-only gets
   `THIS PROGRAM SEEMS TO BE WRITTEN TO RUN ONLY IN TSB NEO. START TSB NEO? (Y/N)`.
   Y: switch to Neo keeping the program in memory (only if it fits: ≤ 30,719 bytes, ending below $8000;
   variables cleared as after RUN), then RUN it. N: run it in Ultra anyway.
   The detector reads literal addresses only ("seems to"); rules and their check against the demo disk:
   reports/1.3-detector.md, tools/neodetect.py. The same warning also fires at `LOAD"x",8,1` when the file's
   header load address is in $8000–$CFFF (decision 11 Nov, task 5.3); everything else is checked at RUN.
5. Delivered as an **EasyFlash CRT** (hardware type 32, up to 1 MB), flashable with EasyProg on EasyFlash /
   EasyFlash 3, loadable on Kung Fu Flash and Ultimate 64 / 1541 Ultimate.
6. At the end: **memory maps** of stock C64, TSB Neo and TSB Ultra side by side in the pagetable.com style,
   built with the generator of Michael Steil's c64ref (BSD-2), three switchable columns (task 7.1).
7. **TSB Ultra start-up screen**: border and background blue (colour 6, $D020/$D021), text light grey
   (colour 15, $0286). Two lines of text, then READY.:
   ```
        *** COMMODORE 64 TSB ULTRA ***
    64K RAM SYSTEM 51199 BASIC BYTES FREE
   ```
   (first line 5 leading spaces, centred; second line 1 leading space). The byte count is calculated at
   boot like a stock C64 (MEMSIZ − TXTTAB: $D000 − $0801 = 51199), never a typed-in constant. Gate G6 gets a pixel-exact
   golden of this screen.
## Decisions (Fafa, 11 Nov)
1. **SWITCHSCREEN is Neo-only.** Target: **20 Neo-only / 19 Ultra** of the 39 demos (the 19 in
   reports/1.3-demo-baseline.md plus SWITCHSCREEN, flagged by the U2+ rule N5). tests/detector/expected.json
   enforces it (`_target`). Gate wording from now on: G1 "detector rules flag the 20 Neo-only programs and none of
   the other 19"; G4 "the 19 Ultra-compatible demos match their goldens in Ultra"; G5 "no warning on the 19
   Ultra-compatible demos". (The plan's gate table still says 19/20 until it is updated from the chat.)
2. **LOAD-time warning:** `LOAD"x",8,1` with a header load address in $8000–$CFFF gives the Neo-only warning
   (task 5.3). Everything else is checked at RUN. On the demo disk 8 files would warn (`neodetect.py --load`,
   list in expected.json `_load_warn`); none of the 19 Ultra demos loads one.
3. **SECURE in Ultra gives an error instead of hanging** (task 4.1). Neo is untouched (it still hangs).
4. **DISPLAY with MEM on returns the real new screen address in Ultra** (task 4.3), i.e. where Ultra keeps the
   MEM screen, not Neo's $CC00.
5. **Task 1.5:** the test corpus gets a corrected copy of DO-TEST.DMO (FETCH into a string variable); the original
   disk stays untouched. OLD-AT stays as it is. IMG VIEWER always runs with an REU.
6. **Tokenizer:** Neo keeps the ELSEOPEN bug; Ultra fixes it. The whole class (a TSB keyword whose stored index
   byte plus the following text reads as a V2 keyword) is listed in reports/1.5-tokenizer-collisions.md. Ultra must
   produce Neo's exact bytes for every line Neo tokenizes correctly (all 1966 corpus lines and all command
   scenarios); the fixed cases are marked as intended differences.

## Test machines (Fafa, 11 Nov)
- Fafa's drives: real 1541, Pi1541, SD2IEC. VICE true-drive 1541 emulation stands in for the first two. The SD2IEC
  cannot be emulated: real hardware only (task 2.5). Never use VICE's virtual/filesystem drive as a stand-in.
- Matrix: PAL/NTSC x KERNAL (stock | JiffyDOS 6.01) x 1541 DOS ROM (stock | JiffyDOS) = 8 machines, `tests/matrix.sh`.
  Every change: full demo + command suites on pal-stock-stock and ntsc-stock-stock, disk-heavy subset on all 8
  (`tests/matrix.sh change`). Before each gate: full suites on all 8 (`tests/matrix.sh gate`). Step 2.0 includes the
  Neo baseline on all 8 for the released CRT and the v0.1 EasyFlash CRT (reports/2.0-machine-matrix.md).
- JiffyDOS ROMs are commercial: corpus/roms/ is git-ignored, never commit them.
- Neo switches off the JiffyDOS function keys at boot (`stx $9b`, TSBneo/tsbneo.a line 336). Ultra must do the same.
- **D-2.0a (decided):** MERGE under the JiffyDOS KERNAL: Neo keeps the bug (`MERGE "x"` without device loads absolute,
  SA $6F); Ultra fixes it (secondary address 0 before MERGE's LOAD, so it always appends). Ultra gets a test for it
  on kernal=jiffy.
- **D-2.0b (decided 29 Nov):** TSB.HSG split screen on NTSC: Neo unchanged; Ultra adjusts the delay loop
  from $02A6. Add a picture-based check of the split screen on PAL and NTSC (memory goldens can't see it).
- Optional machine `oldntsc` (VICE `-model oldntsc`, VIC-II 6567R56A, 64 cycles/line): in tests/matrix.sh on request
  only, not in the default runs (Fafa's NTSC C64 has the 6567R8, 1 Jan 2027).

Ultra also publishes a compatibility address map (jiffy counter, hooks, entry points, settings) so
Neo-only programs can be ported by changing addresses.
Open decisions: D3 public vs personal release (interpreter base, licensing; moot for Ultra, relevant for Ultra-51).
D4 decided 29 Nov (median <= 10%, worst <= 15% over Neo). G2 is the go/no-go: if 51,199 bytes with graphics at acceptable speed fails,
the cartridge ships as TSB Neo + GO 64 only.

## Working split
- This Claude Code session (on the Mac) does the build and test work in this repo.
- The plan doc is maintained from the claude.ai chat. Put results the plan needs in reports/
  (one markdown file per task, e.g. reports/1.3-demo-baseline.md) so they can be picked up there.

## Facts established (verified, don't re-derive)
- The released CRT is Magic Desk (type 19, 8 x 8K). A launcher copies TSB to RAM $8000-$CFFF and
  switches the cartridge off. Boot shows 30719 BASIC BYTES FREE, MEMSIZ $8000.
- `make build` reproduces the CRT's TSB image byte for byte except the key table at $C657-$C74F.
- TSB calls 57 BASIC ROM routines and 44 KERNAL routines, with about 213 pointer-indirect accesses.
- TSB is not 100% Simons-compatible: about 25 Simons commands were rewritten (C64-Wiki TSB page).
- Hard requirement from Fafa: every program on corpus/tsbneo_260228.d64 must run flawlessly.
  Those demos load data and extensions to fixed addresses ($033C, $0400, $2000, $3800, $4000,
  $6000, $7000, $7400, $7800, $C000, $CA00, $CB00, $CC00, $E000). In the decided design they are met
  two ways: programs that reach into TSB ($8000-$CFFF) run in TSB Neo after the RUN warning; the rest
  must run unchanged in Ultra (addresses below $8000 and $E000 stay as they are).
- The demo baseline (plan task 1.1, file reports/1.3-demo-baseline.md) found that the demos also PEEK/POKE/SYS into TSB code at $8000-$BFFF (patch points, tables,
  hook vectors); see the table in reports/1.3-demo-baseline.md. IMG VIEWER and WRITEIMAGES2REU need an REU.
- The harness must not pass -busdevice8: it makes VICE's virtual IEC device answer instead of the emulated 1541
  (status "73,VIRTUAL DRIVE EMULATION V3.5"). With the real 1541 emulation SHOW DRIVES works; only DO-TEST, OLD-AT
  and IMG VIEWER without REU misbehave on Neo (handled by decision 5 of 11 Nov).
- TSB's tokenizer: TSB keywords first (table order), then V2 CRUNCH; index bytes that V2 crunches into operator tokens
  are stored EOR $8F (X!, CLS, MAP). Bug: typed ELSEOPEN becomes NO ERROR+"PEN". tools/tsblist.crunch mirrors it
  (1966/1967 corpus lines byte-identical; the odd one cannot be typed).
- The released CRT holds the **disk** build of TSB Neo (`cartridge = 0`: SECURE is keyword 64, overlays load from disk),
  not the `cartridge = 1` variant (MONITOR as keyword 64, LOCAL/GLOBAL = BAD MODE), which was never released.
  build/tsbneo_ref.bin = disk build with the key-table padding $C657-$C74F as $00 = the released image, byte for byte.
- TSB Ultra v0.1 (task 1.4) = build/TSBUltra.crt, EasyFlash: boot code in ROMH bank 0, the released launcher + TSB image
  in ROML banks 0-2 (2 bytes differ: cart off via $DE02=$04). Same 64K RAM at READY as the released CRT. Commodore key
  held at reset = GO 64 path (stock C64). reports/1.4-easyflash-crt.md.
- EasyFlash RAM at $DF00-$DFFF overlaps the REU registers: with both in VICE, reads of $DF00 return EasyFlash RAM; DMA
  still works. TSB Neo writes $DF01-$DF08 at boot. Ultra's $DF00 code (task 2.1) must avoid $DF00-$DF0A.
- SHOW DRIVES is timing-fragile (ST=-128 test; device 16 sometimes -125), on the released CRT too.
- Tokenizer collision class (decision 6): 18 keywords whose number byte is a letter, 68 combinations,
  reports/1.5-tokenizer-collisions.md. Ultra rule: tools/tsblist.crunch(ultra=True); 12,905 lines typed into Neo are in
  tests/tokenizer/neo_typed.tsv. DO's number byte is `"`: the rest of a DO line is plain text by design (DONE, DO NULL).
- JiffyDOS (VICE): the KERNAL banner reads `JIFFYDOS V6.01 (C)1989 CMD` / `C-64 BASIC V2`; the 1541 ROM answers
  `73,JIFFYDOS 5.0 1541`. JiffyDOS LOAD runs with IRQs off (20K in < 1 s). TSB Neo `MERGE "x"` without a device number
  fails under the JiffyDOS KERNAL (its default-device routine leaves SA $6F, so the LOAD is absolute and overwrites the
  program); `MERGE "x",8` works. reports/2.0-machine-matrix.md.
- Bank-switching core (task 2.1, reports/2.1-core.md): additions/ultra/core.a. Flash code runs in EasyFlash 16K mode with
  $01=$37; $35 = RAM at $8000-$BFFF/$E000-$FFFF with I/O (slow path), $34 = all RAM (under I/O). Core at $DF0B-$DFFD
  (EasyFlash RAM; $DF00-$DF0A never touched) and $FF40-$FFFF (RAM under the KERNAL, CPU vectors in RAM; Ultra must keep
  programs out of it). FETCH/STORE macros: fast path for pointer high bytes $00-$7E and $C0-$FF; $7F is slow too
  (pointer+Y can cross into $80xx). Cycles: FETCH 15/16 fast, 53 slow; STORE 30/31 fast, 80 slow; far call 204.
  Switch banks only via FAR stubs or core_bank-then-$DE00. IRQ/NMI always reach the KERNAL in $37 + bank 0.
- A LOAD inside a program restarts it from the first line with variables kept, also TSB's LOAD name,dev,0,addr
  (hence the corpus idiom IF A=0 THEN A=1:LOAD ...). SECURE (ON/OFF/0) hangs TSB Neo.

## Running tests on this Mac
- VICE (Fafa, 25 Dec): the harness stays on **VICE 3.10**, the version of all goldens, in build/vice-3.10 (bin/ and share/
  only). tools/vicemon.py (find_vice) extracts it on first use from ~/Applications/VICE-3.10-bluetooth-fix.zip and runs it
  by explicit path; override with X64SC=... and VICE_DATA=... Nothing is installed outside the project, never put it in
  PATH, and never touch Fafa's own VICE 3.11 in /Applications.
- VICE programs run with a private home and config in build/vice-home (vice_env, `-config` plus `-default`): the harness
  never reads or writes ~/.config/vice. Start x64sc and c1541 only through vicemon (Vice, c1541()).
- VICE 3.11 as a check only (25 Dec; before the REU scenarios were dropped on Ultra CRTs): same results as 3.10 except the 4 scenarios with an REU (img_viewer_koala,
  img_viewer_artstudio, writeimages2reu, tsb_reu). 3.11 detects that EasyFlash and REU answer at the same address and
  stops with an "I/O read collision" box (headless: timeout); no goldens for 3.11. reports/B4-ultra-features.md.
- vicemon.py passes `+VICIIvsync`: with SDL3 behind Homebrew's sdl2-compat every monitor stop otherwise sleeps ~20 ms.
- `make test` needs the released CRT copied to build/TSBneo.crt (source: corpus/simons/TSBneo_md_260228_disklike.crt).
- Demo run: SCRFLAGS=-l tools/run_demo.sh build/TSBneo.crt corpus/tsbneo_260228.d64 center.dmo /tmp/x.bin
  (program names in lower case; -l decodes the lower/upper case charset).
- macOS harness verified (10 Nov): `make test` passes in ~9 s. VICE is driven through its binary monitor
  (tools/vicemon.py), with no window (SDL_VIDEODRIVER=dummy). The old -moncommands approach hung: SDL VICE ignores `quit`.
- Demo baseline: `make test-demos` (44 scenarios: the 43 + do_test_fixed in tests/demos.json vs tests/golden/, ~6 min); see
  reports/1.3-demo-baseline.md. tools/tsblist.py lists TSB programs from the D64.
- Command suite: `make test-commands` (22 scenarios in tests/commands.json, programs in tests/commands/*.bas,
  goldens in tests/golden/commands/, ~1 min); see reports/1.2-command-suite.md.
- Neo-only detector: tools/neodetect.py (`--load` for the LOAD,8,1 check); `make test` runs tests/detector.sh and
  tests/crunch_corpus.py.
- EasyFlash CRT: `make build` makes build/TSBUltra.crt; `make test` runs tests/ef_tsbultra.py. Baselines on it:
  tests/demos_tsbneo.sh build/TSBUltra.crt, tests/commands_tsbneo.sh build/TSBUltra.crt.
- Machines: `--video pal|ntsc --kernal stock|jiffy --dos stock|jiffy` on tools/demo_capture.py and tools/vicemon.py
  (or env C64_VIDEO/C64_KERNAL/C64_DOS). VICE 3.10 options used: `-model c64|ntsc`, `-kernal <file>`, `-dos1541 <file>`.
  Goldens are pal-stock-stock only; JiffyDOS identity text (banner, drive ID) is mapped back before comparing;
  accepted machine-specific differences are a scenario's `known` list (status KNOWN; optional `"crt"` regex for
  Neo-only differences). `tests/matrix.sh change|gate|disk|oldntsc`. The music SID traces start at the first note
  (`"from": "gate"`). VICE runs with `-raminitrandomchance 0 -seed 1` (random power-on RAM made parallel runs flaky), and typed keys are
  written into $0277/$C6 by the harness at KERNAL IRQ entries, not by VICE's keybuf (`tests/stress_typing.sh`).
- Core spike: `make test` runs tests/core21.py (build/spike21.crt) on PAL and NTSC; tests/matrix.sh runs it per machine.
- Phase B1 (reports/B1-ultra38-design.md): `make bench` profiles tests/bench/*.bas on Neo and runs the Ultra cost model
  (~5 min, not part of `make test`); `make test` runs tests/neo_inventory.py; tests/detector.sh checks both detector targets
  (ultra51 decided, ultra38 provisional in tests/detector/expected_ultra38.json; rules to be redone in B4.4, decision 7).
- Phase B2: `make build` also makes build/u38_b21.crt (speed spike, Neo in RAM with the stubs, MEMSIZ $6000) and
  build/u38_spike.crt (flash spike) from tools/u38gen.py; `make test` runs tests/u38_gen.py and tests/u38_spike.py --quick
  (PAL/NTSC); `make test-u38` the full spike tests; `make bench38` the cycle-exact timings (tools/u38bench.py: CIA 2 as
  a 32-bit counter, RUN to READY, MEMSIZ $6000 on every system); `tests/matrix.sh spike38` all 8 machines.
  tools/trace38.py / trace38f.py single-step a spike to find where TSB code went wrong.
- Ultra facts (B2, verified in VICE): the cartridge is on exactly when $01 bit 0 is clear; switches write $01 first,
  $DE02 second. $DF0B-$DFFD is full (228/243). BASIC's EVAL pops its caller's return for unary minus/NOT (no frames on
  the V2 IEVAL path); CLR/NEW reset SP to $FA keeping one return; $E3BF writes $01FC/$01FD; the KERNAL reset looks
  for CBM80 before it sets $01 (set $37 first); TSB Neo's RAM NMI vector does not restore the port (Neo cannot take NMIs
  while its KERNAL is off).
- Ultra facts (B3, VICE): the REU decodes A0-A4 only (registers mirrored every 32 bytes over $DF00-$DFFF), so
  writes to the RAM core at $DF0B+ also hit REU registers; runtime core variables sit at mirror offsets $0B-$1F, and
  the launcher restores the REU's power-on values after copying the core. An interrupt with $01 bit 0 clear may come
  from user code at $A000 with the cartridge off: `cartst` checks the signature $A5 $5C at $B800 (common block).
  Ultra CRTs: the harness applies Neo's start state ("Neo look"); intended per-checkpoint differences are a
  scenario's `intended` list (goldens in tests/golden/ultra/; optional video/kernal/dos keys as on `known`; `either` for timing-dependent results); since B4 tests/matrix.sh
  runs the whole demo suite on them (Neo-set programs after the warning's Y).
  `make bench-ultra` = the D4 table; tests/u38_ultra_ram.py = decision 6's $A000 test.
- Ultra facts (B4, VICE): RAM core at $DF20-$DFFF (run-time bytes at REU mirror offsets $0B-$1F: core_bank $DF2B,
  t_a, t_p, jv; tools/u38crt.py refuses a core byte that would start an REU DMA). Parts of the flash build may have
  several address ranges (SCRSV/SCRLD: byte loops RAM part S, parameter code in bank 4). B4 code in bank 8
  (additions/ultra38/b4.a): start-up screen, GO table, MEM RESERVE n (provisional reserve command; final keyword
  open), LOAD's reservation; with U38_NEOCHECK only: detector (bitmaps from tools/neolabels.py), warning, switch. ROML bank 4 (U38_NEOCHECK only) = the v0.1 launcher with
  NEO_KEEP (switch keeping the program: record in EasyFlash RAM $DF3A-$DF3F, relink at $033C). TSB Neo's PRINT USING
  rounding reads leftover bytes at $0100 (FOUT buffer): the v0.1 copy loop must stay byte-identical there. TSB's
  RESUME NEXT goes on at the next line, not the next statement. JiffyDOS's fast LOAD does not call ISTOP ($0328); no KERNAL
  (stock or JiffyDOS) keeps a ,1 file's start address after LOAD ($C1/$C2 is the RAM test's leftover $A000).
  A direct-mode LOAD,8,1 leaves VARTAB at the load's end (stock C64 and Neo too: ?OUT OF MEMORY until NEW).
  tools/u38free.py DIR: free bytes per flash bank and in the always-visible RAM helpers. Error 46 = ?ILLEGAL ULTRA ACCESS ERROR (TSB prints its
  errors with two spaces before ERROR, as TSB Neo). TSB.HSG NTSC split: ldx #$1c at $79AF (D-2.0b); old NTSC
  (6567R56A) not clean with either value. With U38_NEOCHECK the harness answers Ultra's Neo-only warning with Y (tools/demo_capture.py)
  and checks it against tests/detector/expected_ultra.json; tests/u38_b4.py, tests/u38_hsg_split.py,
  tests/u38_hwtest.py (tests/hw/ultra-hwtest.d64, goldens tests/golden/hwtest/<machine>.txt).
- ACME is needed for `make build` (`brew install acme`, or tools/setup-linux.sh on Linux).

## Rules
- Never commit Simons' BASIC or other Commodore ROM images: corpus/simons/ is git-ignored.
- Every change keeps `make test` green; new tests go in tests/.
- Fafa wants calibrated claims: label conclusions [Certain]/[Likely]/[Guessing].
