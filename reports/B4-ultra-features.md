# B4 — TSB Ultra features

Phase B4 of the plan, decisions of 29 Nov (CLAUDE.md, "Decisions for B4"), revised after Fafa's review of 30 Nov
(next section). Build: `make build` → **build/u38_spike.crt** (TSB Ultra; it does not support an REU, see
"26 Dec"). All results are from VICE 3.10 unless marked otherwise. First real-hardware
runs: 13 Dec, 26 Dec, 1 Jan and 2 Jan 2027 (next sections).

## 2 Jan 2027: retest on the NTSC breadbin; the repair runs before READY.

**Real hardware (Fafa, 2 Jan 2027)** [Certain, reported by Fafa]: the NTSC breadbin of 1 Jan (6567R8, stock KERNAL, Kung Fu
Flash), build a7daf92.

| Check | Result |
|---|---|
| Boot; border colour kept after RETURN | pass |
| FB64 exit repairs colours, character set and vectors | pass, with the defect below |
| RUN/STOP+RESTORE, SYS 64738 | pass |
| Hardware test 1.2 | 10/10 (start-up screen skipped) |
| Split screen (HSGSPLIT: GRAPHICS, £H, £IS,10,20, £I1) | Ultra: stable edges, no flicker. TSB Neo: flicker at the right end of the top edge |

The split screen confirms the **D-2.0b fix on real NTSC hardware**; until now it was checked only in VICE.

**Defect:** after FB64 exits, "ready." itself was still in colour 14 (light blue), everything typed after it in colour 15.
Cause: FB64 resets the screen (CINT) and restarts BASIC, which prints READY. before the main-loop hook (`sloop`) runs the
repair. Reproduced in VICE [Certain] with RESTOR, CINT and the BASIC warm start (SYS 65418:SYS 65409:SYS 58235, $E37B). The
a7daf92 CRT shows the same after any program that ends after RESTOR + CINT, and its error messages were in colour 14 too.

**Fix (Ultra only; TSB Neo unchanged):** the same check also runs in TSB's $0300 handler (`warmstart`, at `serrout`), before READY. or
an error message is printed. The checks in the main loop and at RUN stay, and so do the rules: the look comes back only if one of
the five vectors held its ROM default, and $0314 is set whatever it holds only in `sloop`, as in TSB Neo.

- While ON ERROR is active, an error goes on with the program and nothing is printed: the check does not run there, so a
  running program's vectors and colours are not touched by an error.
- Code: `u38_vecerr` (bank 8, b4.a), hook from tools/u38gen.py. Always-visible RAM: 0 bytes (31 still free); bank 1: 281 -> 257
  free, bank 8: 3,872 -> 3,864. Cost (VICE, screen off): 418 cycles each time the $0300 handler ends in direct mode,
  610 when all five vectors are repaired. Nothing per statement, so D4 was not measured again.
- **Limit** [Certain, VICE]: STOP (and the STOP key) after RESTOR + CINT still prints "break in ..." and "ready." in colour 14:
  BASIC V2 prints them without going through $0300. The repair itself follows right after, in the main loop, as before.

**Tests:** tests/u38_repair.py, now 20 cases. New: the sequence above ("ready." in colour RAM 15, lower/upper case, C= + SHIFT
locked, vectors, then RUN/STOP+RESTORE); a program that ends after RESTOR + CINT; the same with three errors (two of BASIC V2's,
one of TSB's; message and "ready." in colour 15); ON ERROR going on with the program. The a7daf92 CRT fails these four.

**Gate (2 Jan 2027, this CRT)** [Certain, VICE]: `make test` green; `tests/matrix.sh spike38` **PASS on all 8 machines**
(u38_repair 20/20 on each); demo suite 23/23 on pal-stock-stock and ntsc-stock-stock (18 skipped "needs TSB Neo", 3 "needs REU").
Not run again, as decided: the command suite and the demos on the other 6 machines. Logs: build/gate_2jan.txt,
build/make_test_2jan.log, build/demos_2jan_pal.log, build/demos_2jan_ntsc.log.

## 1 Jan 2027: 80s NTSC breadbin; Ultra repairs itself after RESTOR

**Real hardware (Fafa, 1 Jan 2027)** [Certain, reported by Fafa]: NTSC breadbin from the 80s, stock KERNAL, cartridge on a
Kung Fu Flash, SD2IEC drive. First real NTSC machine and first SD2IEC run.

| Check | Result |
|---|---|
| Boot | correct |
| Hardware test 1.2 | 10 pass, 0 fail (start-up screen skipped: FB64 had cleared it); video NTSC, 263 lines, 6567R8; KERNAL stock |
| RUN/STOP+RESTORE, SYS 64738 before FB64 | correct |
| After the SD2IEC file browser FB64 exits | **stock screen** (light blue/blue, upper case), RUN/STOP+RESTORE gives the stock screen too; TSB commands work |

The VIC-II is the normal 6567R8 (65 cycles), not the 6567R56A, so the optional `oldntsc` machine is not needed for it.

**Cause** [Likely: FB64's code was not examined; the symptoms are reproduced in VICE with SYS 65418:SYS 65409]: FB64 calls the
KERNAL's RESTOR ($FF8A) and CINT ($FF81) when it exits. $0314-$0333 go back to the ROM defaults and the BASIC vectors
survive. TSB's own main-loop hook then set only $0314 again, so RESTORE, BRK, LOAD and SAVE stayed with the KERNAL: no
Ultra look after RESTORE, and no automatic Ultra memory reservation at LOAD.

**Decisions (Fafa, 1 Jan 2027, with the follow-up of the same day), Ultra only; TSB Neo unchanged: Ultra repairs itself.**

- Inventory [Certain, VICE, stock and JiffyDOS KERNAL]: Ultra, like TSB Neo, installs exactly five vectors in $0314-$0333:
  **$0314 IRQ, $0316 BRK, $0318 NMI, $0330 LOAD, $0332 SAVE**. The test checks this list after power-on.
- At the return to direct mode (IMAIN, `sloop`) and at RUN (`ipr3`), each of the five that equals its entry in the
  KERNAL's own RESTOR table ($FD30, read from the ROM in the machine) gets Ultra's value again. Any other value stays.
- Follow-up: **$0314 is then set at every `ready.`, whatever it holds, exactly as in TSB Neo** (at RUN it is not). This alone never
  brings the look back: colours and character set of the user or a program stay.
- Only if at least one held its ROM default: border 6, background 6, text 15, lower/upper case, C= + SHIFT locked. The screen is not
  cleared. The registers are written directly, because CHR$(14)/CHR$(8) would go to a printer while CMD is active.
- Code in flash (bank 8, additions/ultra38/b4.a `u38_vecrun`, `u38_vecfix`, `u38_look`). **Always-visible RAM used:
  0 bytes** (31 still free). Bank 1: 329 -> 281 free, bank 8: 3,988 -> 3,872.
- **Cost** (measured in VICE, screen off, far call included): **398 cycles per return to direct mode, 423 per RUN** (about
  0.4 ms); 590 when all five are repaired. Nothing per statement: no hot path changed, so D4 was not measured again.

**SYS 64738 does not recover Ultra when a program also resets $0300-$030B** (JSR $E453); the decision expected it to.
Ultra sees the SYS only through $0308, which is stock then, and the cartridge is off, so the KERNAL reset gives a
**stock C64**. **Only the reset button (or power) brings Ultra back** [Certain, VICE].

**First version and follow-up.** The first version (commit 2b49146) left a program's own IRQ handler in place at `ready.`, with an
exception for TSB.HSG, whose split screen (`\I`) saves $0314 and chains to it: with its handler still there, the next
run would chain it to itself and hang. Fafa's follow-up returns $0314 to TSB Neo's behaviour, so the exception is gone. The
ROM-default check runs just before `sloop`'s own store to $0314, in the same SEI; after the store a reset $0314 could
not be told any more.

Also by the decision's wording: CINT alone changes the colours and resets no vector, so nothing is repaired (RUN/STOP+RESTORE
gives Ultra's look). A program that puts one of the five back to its ROM default on purpose (POKE 788,49:POKE 789,234)
counts as reset: Ultra's vector and look come back at `ready.`.

**Tests:** tests/u38_repair.py, 16 cases, in `make test` (PAL, NTSC), `make test-u38` and every machine's spike38 run:

| Case | Result |
|---|---|
| RESTOR + CINT in direct mode; then RUN/STOP+RESTORE | five vectors and look back; RESTORE gives Ultra's look |
| RESTOR alone | look back, the text on the screen stays |
| RESTOR + CINT in a program, then RUN of a FLASH / a PLAY program | both work |
| RESTOR and RUN with no `ready.` between (one line; inside a program) | FLASH and PLAY work (the RUN hook) |
| Own IRQ handler | runs during the program, replaced at `ready.` as in TSB Neo; colours, character set and lock unchanged |
| Own IRQ handler after RESTOR | replaced at `ready.`, and the look comes back |
| Own IRQ handler set just before RUN | stays while the program runs, look unchanged |
| POKE 53280,0:POKE 53281,0 in direct mode | colours stay (more lines and a RUN included) |
| Own NMI vector | stays, colours untouched |
| TSB.HSG split screen left on, program run twice | TSB's IRQ back both times, no hang |
| JSR $E453 | limit as above; the reset button recovers |

The CRT of 26 Dec failed 9 of the first version's 14 cases. RESTORE is simulated at CPU level, as in u38_reset.

**TSB Neo's CRT** (unchanged; `tests/u38_repair.py --neo`, PAL/NTSC, stock/JiffyDOS) [Certain, VICE]: the same behaviour after RESTOR
+ CINT, as expected: only $0314 comes back, the look stays stock, also after RUN/STOP+RESTORE.

**FB64 itself was not run in VICE,** which does not emulate the SD2IEC. Fafa's run on the real machine: 2 Jan, above.

**Gate of the follow-up (1 Jan 2027, this CRT)** [Certain, VICE]: `make test` green; `tests/matrix.sh spike38` **PASS on all 8
machines** (u38_repair 16/16 on each); demo suite 23/23 on pal-stock-stock and ntsc-stock-stock (18 skipped "needs TSB Neo", 3
"needs REU"). As decided, the command suite and the demos on the other 6 machines were not run again. Logs:
build/gate_1jan2.txt, build/make_test_1jan2.log, build/demos_1jan2_pal.log, build/demos_1jan2_ntsc.log.

**Gate of the first version (1 Jan 2027)** [Certain, VICE]: `make test` green; `tests/matrix.sh gate build/u38_spike.crt` **PASS on all 8
machines** in one run: demos 23/23 (22/23 + show_drives known on pal-jiffy-stock, ntsc-jiffy-stock and pal-jiffy-jiffy; 18
skipped "needs TSB Neo", 3 "needs REU"), commands 21/21 (1 "needs REU"), core21 and all Ultra tests with u38_repair 14/14;
`tests/matrix.sh spike38` PASS on all 8 again. TSB Neo's CRT is unchanged, its gate was not run. The U38_NEOCHECK build
assembles (21 bytes of always-visible RAM, 210 of bank 8 free) but was not tested. Logs: build/make_test_1jan.log,
build/matrix_gate_1jan_ultra.txt, build/matrix_spike38_1jan.txt.

## 26 Dec: Commodore 64 Ultimate; Ultra does not support an REU

**Real hardware (Fafa, 26 Dec)** [Certain, reported by Fafa]: Commodore 64 Ultimate (Commodore's machine, firmware 1.2.1), PAL,
stock KERNAL, REU enabled with 512 KB, "Cartridge Preference: Auto", cartridge build/u38_reu.crt (the former REU-aware
variant: the same flash contents as build/u38_spike.crt, header subtype 1).

| Check | Result |
|---|---|
| Boot | correct |
| Hardware test 1.2 | 11 pass, 0 fail; video PAL, 312 lines, 6569; KERNAL stock |
| RUN/STOP+RESTORE, SYS 64738 | correct |
| tests/commands/tsb_reu.bas | **wrong**: 0 0 / 34 0 / 255 0 / 239 instead of 17 17 / 17 17 / 34 34 / 255 |
| Raw REU stash and fetch of two screen bytes ($DF01 = 144, then 145) | **nothing restored** under Ultra; the same test with no cartridge works on this machine |

So the C64U does not give Ultra and the REU the I/O2 page ($DF00-$DFFF) at the same time, and no REU transfer happens
under Ultra. (Tested with this firmware and this cartridge setting.) VICE 3.10 allowed the combination, so the REU passes
seen there on Ultra CRTs said nothing about hardware.

**Decision (Fafa, 26 Dec): Ultra does not support an REU.** On the C64 that Ultra targets, a cartridge and an REU could not
be used together: one expansion port, and an EasyFlash fills all of $DF00-$DFFF. REU programs run in TSB Neo loaded from
disk with the REU attached.

- The REU-aware CRT is gone from the build: `make build` makes build/u38_spike.crt as the only TSB Ultra cartridge (next
  to the test spikes and v0.1). `--subtype` stays in tools/u38crt.py, unused. The RAM core stays at $DF20;
  build/u38_spike.crt is byte-identical to the one before this change [Certain].
- Tests on Ultra CRTs: img_viewer_koala, img_viewer_artstudio, writeimages2reu (with SHOWIMAGESINREU) and tsb_reu are
  `SKIP needs REU: TSB Neo from disk`. They run on build/TSBneo.crt as before.
- **New check of the recommended path**, tests/neo_disk_reu.sh (`make test-neo-disk`): no cartridge, 512 KB REU, the TSB
  Neo disk's own loader (LOAD"TSB",8 / RUN, which loads TSB.NEO), then the four scenarios against TSB Neo's goldens:
  **4/4 on pal-stock-stock and ntsc-stock-stock, and on the 6 JiffyDOS machines too** [Certain, VICE 3.10]. Control:
  the same run without an REU fails (tsb_reu, img_viewer_koala, writeimages2reu), so the check does depend on the REU.
- **Gate:** `make test` green (17 PASS); `tests/matrix.sh gate build/u38_spike.crt` **PASS on all 8 machines** in one run:
  demos 23/23 (22/23 + show_drives known on ntsc-jiffy-stock and pal-jiffy-jiffy; 18 skipped "needs TSB Neo", 3 "needs
  REU"), commands 21/21 (1 "needs REU"), core21 and all Ultra tests; tests/neo_disk_reu.sh PASS on all 8. On
  build/TSBneo.crt the four REU scenarios pass (pal-stock-stock); its full gate was not run. D4 not measured again: the
  CRT did not change. Logs: build/make_test_26dec.log, build/matrix_gate_26dec_ultra.txt, build/matrix/neo_disk/
  [Certain, VICE].

## 13 Dec: first real hardware, and Ultra's look after every reset

**Real hardware (Fafa, 13 Dec)** [Certain, reported by Fafa]: TSB Ultra boots and passes the hardware test 1.1 on a
SixtyClone with a Kawari (PAL), JiffyDOS KERNAL, cartridge on a Kung Fu Flash: 10 pass, the start-up screen check
skipped as designed (the screen was no longer there). JiffyDOS's fast loading works. JiffyDOS's wedge commands do
nothing under Ultra, as under TSB Neo, and break nothing. (C64 Ultimate: 26 Dec, above. EasyFlash 3: still pending.)

**Decisions (Fafa, 13 Dec), Ultra only; TSB Neo's CRT is unchanged.** Every reset gives border 6, background 6, text 15,
the lower/upper-case character set ("ready." in lower case) and C= + SHIFT locked; the start-up rows keep their
capitals (shifted letters).

| Reset path | Before | Now [Certain, VICE] |
|---|---|---|
| power-on, power cycle, reset button, COLD | colours right; upper-case set, C= + SHIFT not locked | all three points |
| **SYS 64738** | **left Ultra: stock C64** (in BASIC state the cartridge is off, so the KERNAL reset found no CBM80) | back into TSB Ultra |
| RUN/STOP+RESTORE (and BRK, the same code) | TSB Neo's sbrk: 11/12/0, not locked | all three points; the rest of sbrk's work kept, the BASIC program too |

- Colours: `tsbcols` (used by COLD and sbrk only) sets 6/6/15 and still returns A = 0, which sbrk stores into $D4, mobbew
  and gmemflag. sbrk prints CHR$(14) as before, then CHR$(8), and CHR$(147), so that colour RAM is 15 too ($E518 leaves
  14 there). The start-up screen starts with CHR$(14), CHR$(8).
- SYS 64738: the SYS path in always-visible RAM (`f_sys`) compares the address with $FCE2, selects the launcher's ROML
  bank and 8K mode and then enters the KERNAL reset. **Limit:** machine code that jumps to $FCE2 itself still gives a
  stock C64 (nothing of Ultra runs at that point; checked); the reset button returns to Ultra.
- Cost: 26 bytes of always-visible RAM (57 → **31 free**), bank 1 340 → 329, bank 2 2,627 → 2,626, bank 8 3,990 → 3,988.
  D4 was not measured again: only SYS got longer, and none of the hot paths changed.
- Tests: tests/u38_reset.py, 12 paths (power-on, power cycle, reset button, SYS 64738 in direct mode / in a program /
  from HIRES, COLD, BRK, RESTORE at ready. / in a BASIC loop / inside PAUSE / with HIRES on); each spoils colours, character
  set and lock first, and checks afterwards that TSB still works. In `make test` (PAL and NTSC) and in every machine's
  spike38 run. RESTORE is simulated at CPU level (VICE's monitor has no key matrix): not yet pressed on real hardware.
- Goldens: tests/golden/u38_boot and COLD's two checkpoints (tests/golden/ultra/commands/tsb_session) recaptured: only
  the screen codes of the letters and $D018 differ. Hardware test disk **1.2**: its start-screen check now tells shifted
  from unshifted capitals; goldens recaptured on all 9 machines, 11/11, only the version line differs.
- U38_NEOCHECK build: its larger RAM helpers ran over the first bytes of bank 1's extras in the assembler's output
  (10 bytes; the production build was exactly at the limit and not affected). Extras moved, and an assembly-time check
  added; the production CRT is byte-identical with the new layout. 21 bytes of always-visible RAM free in that build.

**Why `%*` gives ?NO PROC ERROR under TSB** (for the manual's note on JiffyDOS commands) [Certain, VICE, all three
systems, and tsbneo.a]:
- JiffyDOS finds its commands through two BASIC vectors: $0304 (tokenizer; $EA64 instead of $A57C) and $0300 (error
  handler; $F763 instead of $E38B). TSB takes both for itself at start-up, so JiffyDOS never sees the line.
- TSB then runs the line as BASIC. It lets you call a procedure by its name alone, without EXEC: a statement that
  starts with neither a token nor ":" and has no "=" before its end is taken as such a call (tsbneo.a, ipr1/ipr2). `%*` is
  therefore "EXEC %*", and there is no such PROC. The same happens in Ultra and TSB Neo, with either KERNAL.

| Typed | Under TSB | Why |
|---|---|---|
| `%*` `%"*"` `@` `@$` `@"$"` `←*` | ?NO PROC ERROR | taken as a PROC name |
| `/*` `/"*"` `↑*` | ?SYNTAX ERROR | "/" and "↑" become operator tokens, which go to BASIC V2 |

  What to use instead: LOAD"x",8 for `/x`, LOAD"x",8 and RUN for `↑x`, LOAD"x",8,1 for `%x`, and TSB's own DIR and
  DISK for `@$` and `@command`.

**Gate (13 Dec run):** `make test` green; `tests/matrix.sh gate build/u38_spike.crt`
**PASS on all 8 machines** in one run: demos 26/26 (25/26 + show_drives known on ntsc-jiffy-stock and pal-jiffy-jiffy;
18 scenarios need TSB Neo, skipped), commands 22/22, core21, and the Ultra tests with u38_reset 12/12 and u38_hwtest 11/11;
`tests/matrix.sh spike38` PASS on all 8 again. The character-set change moved no demo: the harness puts TSB Neo's start
state back before each one, so these runs do not show how a demo looks when started from Ultra's own colours. TSB Neo's
CRT is unchanged, its gate was not run. Logs: build/matrix_gate_13dec_ultra.txt, build/matrix_spike38_13dec.txt
[Certain, VICE].

**Check with VICE 3.11 (25 Dec; no goldens changed, the harness stays on 3.10):** `tests/matrix.sh gate
build/u38_spike.crt` with 3.11, all 8 machines [Certain, VICE]:
- Everything without an REU passes: demos 23/23 (show_drives known on three of the JiffyDOS-KERNAL machines), commands
  21/21, all Ultra tests. Only frame counts differ slightly. core21 timed out once (pal-jiffy-jiffy), then passed 3 of 3 alone.
- **The 4 scenarios with an REU fail on every machine** (img_viewer_koala, img_viewer_artstudio, writeimages2reu, tsb_reu).
  3.11 detects that EasyFlash and REU both answer in $DF00-$DFFF and opens an "I/O read collision" box, which no one can
  answer in a headless run. With `-iocollision 2` (AND both values) Ultra does not start: the CPU reads
  00 10 00 00 at $DF20 instead of a9 36 85 01, Ultra's switching core. The same with CRT
  header subtype 1.
- So 3.10 is too lenient here, and 3.11 behaves as the documented hardware limit predicts for a real EasyFlash with an
  REU. Settled on 26 Dec: Ultra does not support an REU (above).
Log: build/matrix_gate_vice311.txt.

## Review of 30 Nov: what changed

| Decision (Fafa, 30 Nov) | Done |
|---|---|
| 1. Neo-only check pending (future release) | Removed from the production build: the check at RUN, LOAD's Neo-only rules (rule 2, start-address test and its extra OPEN 127), the too-large rule, the warning and the switch keeping the program (ROML bank 4's keep launcher is no longer in the CRT). All of it stays in the sources behind the build flag **U38_NEOCHECK** (OFF by default): `U38_NEOCHECK=1 make -B build`. Checked: the flag-on build still passes all of tests/u38_b4.py (detect 19/19, protect, reserve, switch Y/N, too large, load) [Certain, VICE] |
| 1. Kept: LOAD's automatic reservation | Taken from the **end address** after the load ($AE/$AF): end in $A001-$C000 → $A000 up to the end reserved; not on VERIFY ($93). No KERNAL keeps the start address — checked on stock and JiffyDOS KERNAL, each with stock and JiffyDOS 1541: $C1/$C2 still hold the RAM test's $A000 after loads to $C000 and $9800 — so a file ending above $C000 reserves nothing (MEM RESERVE covers it) [Certain, VICE] |
| 2. D!POKE checks both bytes | `u38_dpchk` checks addr and addr+1 (9 bytes of always-visible RAM). Test: D!POKE 40959 without a reservation → ?ILLEGAL ULTRA ACCESS ERROR (b4prot.bas line 96, hardware test) [Certain, VICE] |
| 3. SYS with $01=$36 | documented in CLAUDE.md and the new user notes additions/ultra38/user-notes.md (KERNAL callable, BASIC ROM not) |
| 5. corpus/*.d64 | git-ignored; README.md says where tsbneo_260228.d64 comes from: `tsbneo.d64` in godot64.de's tsb.zip (dated 2026-02-28), byte-identical (SHA-1 664c29d4…) [Certain] |
| 6. B5 documentation note | in CLAUDE.md; the user notes are its first draft |
| Tests | strings.bas back to `b>=32768` (passes: no check). Ultra CRTs: the 24 Ultra programs against TSB Neo's goldens, the 15 Neo-set programs SKIP "needs TSB Neo" (run on build/TSBneo.crt). tests/u38_b4.py default parts: protect, reserve (direct-mode LOAD"B4MC",8,1 + SYS 40960; part of every matrix machine's run), nocheck (a Neo-only program and LOAD"EXT.DIRSELECT",8,1 give no warning). Hardware test 1.1 with the D!POKE case (8 sub-cases), goldens recaptured: 11/11 on all 9 machines |

**Bytes freed by the removal** (tools/u38free.py on both builds) [Certain]:

| | with U38_NEOCHECK | production (flag off) | freed |
|---|---:|---:|---:|
| flash bank 8 (B4 code) | 353 free | **3,969 free** | 3,616 |
| flash bank 2 (LOAD hook) | 2,595 free | 2,627 free | 32 |
| always-visible RAM ($C750-$C9CE helpers) | 47 free | **57 free** | 10 (LOAD's variables) |
| ROML bank 4 (keep launcher) | used | empty | 8K bank |

(The D!POKE fix takes 9 of the 10 RAM bytes: 56 free at the first B4 gate, 57 now.)

**Found on the way** [Certain, VICE]:
- **VICE wrote the EasyFlash CRT back on exit** (EasyFlash "write to .crt" on by default in this VICE build) with
  its own header: name "EasyFlash", version 1.00, subtype 0. The flash bytes were unchanged, so earlier results stand. Fixed: tools/vicemon.py
  passes `+easyflashcrtwrite`.
- additions/ultra38/u38_launcher.a read its RAM images from the fixed path build/u38/fl, so a build in any other
  directory got the default build's $C000 RAM image (the flag-on CRT booted with "0 ULTRA MEMORY BYTES FREE").
  tools/u38crt.py now assembles it in the build directory; the default CRT is unchanged apart from the header name above.
- A direct-mode `LOAD"x",8,1` leaves VARTAB at the load's end on a stock C64, on TSB Neo and on Ultra, so string
  expressions give ?OUT OF MEMORY until NEW; plain SYS/POKE work. The question this raised (LOAD / NEW / SYS
  failed because NEW ended the reservation) is settled: see "NEW keeps the reservation" below.

## NEW keeps the reservation (Fafa, 30 Nov, after the gate)

Decision: NEW keeps the Ultra memory reservation, from MEM RESERVE or from LOAD"x",8,1; only MEM RESERVE 0 or a reset
ends it; RUN, CLR and loading a BASIC program keep it (they already did).

- Change: NEW's reset of the reservation is gone. It was the only job of the hook at bank 1's ipr3 (TSB's
  RUN/NEW/CLR variable clearing) in the production build, so the hook itself is now built only with U38_NEOCHECK
  (where it carries the RUN check). Bank 1: 316 → 340 bytes free, bank 8: 3,969 → 3,990 [Certain].
- LOAD only grows the reservation: lp_resv already compared the new end with the current one (16-bit, store only
  if not lower). Verified, no fix needed [Certain, VICE].
- A reset ends it: the launcher copies the $C000 RAM image again, which holds no reservation [Certain, VICE].
- Tests (tests/u38_b4.py `reserve`, direct mode as typed): LOAD"B4MC",8,1 / SYS 40960; LOAD / NEW / SYS 40960 runs
  without error; LOAD"B4BIG",8,1 ($A000-$A0FF) then LOAD"B4MC",8,1: POKE 41215 no error, POKE 41216 errors;
  MEM RESERVE 2048 / NEW / POKE 41019,1 no error; reset / POKE 41019,1 errors. tests/u38/b4prot.bas line 85:
  MEM RESERVE 2048 / MEM RESERVE 0 / POKE 41019,1 errors (ERRN 46). The hardware test disk is unchanged (1.1): NEW
  and a reset cannot run inside its program, and its MEM RESERVE 0 case already covers the rest.
- Gate: `make test` green; `tests/matrix.sh spike38` PASS on all 8 machines (u38_spike, u38_ultra_ram, u38_b4 with the new cases, u38_hwtest 11/11); the flag-on build (build/u38_neocheck.crt) passes protect and reserve too. No full demo gate (no demo depends on NEW and the reservation). Log: build/matrix_spike38_new.txt [Certain, VICE].

## Summary

| Item | Result |
|---|---|
| B4.1 start-up screen | (13 Dec: lower/upper-case set, shifted capitals, C= + SHIFT locked) rows 1, 3, 4 and colours as tests/golden/u38_boot (tests/u38_spike.py); the hardware test reads the same rows on all 8 machines [Certain, VICE] |
| B4.2 GO | GO 64 (stock C64, 38911), GO NEO (TSB Neo, code as released), GO TO unaffected, GO 51 not a mode (tests/u38_spike.py) [Certain, VICE] |
| B4.3 switch to TSB Neo keeping the program | **pending (U38_NEOCHECK only)**. In that build: Y: TSB Neo boots unchanged, gets the program back, READY, RUN; its code $8000-$BFFF byte-identical to the released image afterwards; the program runs once [Certain, VICE] |
| B4.4 Neo-only check + Ultra memory protection | check **pending (U38_NEOCHECK only)**; protection in the production build (D!POKE both bytes). Check, in the flag build: in ROM (bank 8) and as a Python model, the same walk; **15 Neo-only / 24 Ultra** on the demo disk (+ the disk's boot loader), all 19 synthetic cases agree between ROM, model and the expectation; ?ILLEGAL ULTRA ACCESS ERROR = TSB error 46 [Certain, VICE] |
| B4.5 all demos from Ultra | (since 26 Dec 23/23, the 3 REU scenarios need TSB Neo from disk) **26/26 Ultra-set scenarios** (24 programs) match TSB Neo's goldens on all 8 machines (2 with the old show_drives `known`); the 15 Neo-set programs (18 scenarios) are "needs TSB Neo" and pass on TSB Neo's CRT (44/44, or 43/44 + show_drives known under the JiffyDOS KERNAL); command suite 22/22 [Certain, VICE] |
| B4.6 hardware test disk | tests/hw/ultra-hwtest.d64 version 1.2 (13 Dec; 1.1 added D!POKE 40959 beyond the reservation): 11/11 checks on all 8 matrix machines and on old NTSC, goldens per machine; no check depended on the Neo-only check [Certain, VICE] |
| Decision 1 (REU) | RAM core moved to $DF20-$DFFF. **Ultra does not support an REU** (26 Dec); REU programs: TSB Neo from disk, 4/4 scenarios on all 8 machines [Certain, VICE] |
| Decision 2 (RAM) | SCRSV/SCRLD's RAM part 325 → 96 bytes; B4's new code in bank 8, bank 1 has 316 bytes free (was 83); always-visible RAM 57 bytes free [Certain] |
| Decision 4 (D-2.0b) | NTSC split screen clean in Ultra (100 of 100 sampled frames); TSB Neo unchanged (not clean on NTSC) [Certain, VICE] |
| D4 | **met**: median +4.5% / worst +11.4% (tsb_flow) PAL, +4.4% / +11.3% NTSC vs TSB Neo (targets 10% / 15%), re-measured after the review, same numbers [Certain, VICE cycle counts] |
| Matrix gates | **PASS** on all 8 machines for both CRTs, one clean run each after the review, all suites in the same run (see "Matrix") [Certain, VICE] |

## Decision 1: REU

**Hardware limit (documented):** a real EasyFlash and an REU cannot be used at the same time. The EasyFlash's RAM
answers every read in $DF00-$DFFF, and an REU decodes the same page (its registers repeat every 32 bytes), so both
drive the bus [Likely — the bus conflict follows from both decoding the page; not measured on hardware]. TSB Ultra on a
real EasyFlash / EasyFlash 3 therefore runs without an REU.

**Ultimate family:** the plan was an "REU-aware EasyFlash" CRT variant (header subtype 1). Dropped on 26 Dec: on the C64
Ultimate no REU transfer works under Ultra. What stays:

- $DF00-$DF1F stays unused: the RAM core moved from $DF0B to **$DF20-$DFFF** (211 of 224 bytes). The KERNAL-off
  helpers k_rd/k_rmw (24 bytes, two of them written at run time) moved to always-visible RAM.
- Bytes written at run time (core_bank, t_a, t_p, jv) sit at $DF2B-$DF30 = REU mirror offsets $0B-$10, which are
  unused REU registers. Two layout pads keep the byte $DF off the command-register mirrors $DF81/$DFA1/$DFE1;
  tools/u38crt.py refuses a core that would start a DMA when the launcher copies it.

## Decision 2: always-visible RAM

- SCRSV/SCRLD: only its byte loops run from RAM now (part S: ss1-ss5, distr, the bitmap loop with port $34; 96
  bytes). Its parameter code (chkstate, the SCRLD/SCRSV headers, RESTORE, intro, DEF, chkfchlen, scrrest) is flash,
  as more address ranges of part D (bank 4). The four bytes TSB Neo patches there are RAM variables (u38_skipslo/shi,
  u38_vramhi, u38_bmphi). The generator now allows a part to have several address ranges (chained `!pseudopc`).
- Freed: 225 bytes of $C750-$C9CE, used by the 21 bytes of decision 1 (the k_* helpers) and B4's RAM code (POKE/SYS
  fast path, the Ultra memory check, LOAD's variables). Free: 56 bytes at the first B4 gate; 57 since 30 Nov (LOAD's variables gone with the Neo-only check, D!POKE's second check added). Ultra memory's 64-byte block
  copy reserve (decision 8) is kept.
- Bank use (bytes free below the common block): bank 1 316, bank 2 2595, bank 3 1356, bank 4 3532, bank 5 2128,
  bank 6 3061, bank 7 2869, **bank 8 348** (B4 code + tables; 3,969 since the Neo-only check is pending), bank 9 4336.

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

## B4.3: switch to TSB Neo keeping the program (pending: U38_NEOCHECK build only)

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

### Rules (decision 3a) — pending: U38_NEOCHECK build only (Fafa, 30 Nov)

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
  D!POKE is my addition to the list (it is a POKE of two bytes); since 30 Nov it checks both bytes.
- The reservation is the first n bytes of $A000-$BFFF: `MEM RESERVE n` (0-8192, 0 ends it; B4's provisional form —
  the final keyword comes with the Ultra memory feature after the tokenizer check) or LOAD's automatic reservation (since
  30 Nov: a load that ends in $A001-$C000 reserves up to its end; a file ending above $C000 reserves nothing). NEW and a reset end it; RUN and CLR keep it.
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

After the review (decision 1) the production cartridge has no Neo-only check, so the demo suite is split by
tests/detector/expected_ultra.json (tools/demo_capture.py):

- **Ultra set: 24 programs, 26 scenarios.** The harness types LOAD and RUN as for TSB Neo and compares with TSB Neo's
  goldens. Result: **26/26** on all 8 machines; on ntsc-jiffy-stock and pal-jiffy-jiffy show_drives is the old
  `known` (ST=-128 bus timing under the JiffyDOS KERNAL, both CRTs) [Certain, VICE]. check_detect_sprites (timing,
  B3) accepts either result (TSB Neo's or the Ultra one), as accepted on 30 Nov.
- **Neo set: 15 programs, 18 scenarios — "needs TSB Neo".** On an Ultra CRT these are reported as
  `SKIP needs TSB Neo` (not a failure); they are tested on TSB Neo only (build/TSBneo.crt: 44/44 on the 4 stock-KERNAL
  machines, 43/44 + show_drives known on the 4 JiffyDOS-KERNAL ones). Programs (scenarios): tsbdemo_graphics,
  tsbdemo_basic, tsbdemo_keywords, tsbdemo_exit_speed (the TSB demo, 4 scenarios), TEXT-IN-GFX, GRAFIKFONTS, MAYHEM,
  4FACHZOOM, SCREENS, MAP, MULTIMAP, BLOCKCOPY, DIRSELECT, SOUND2, NEOBLISTER, SMON, EXTINSTALLER, OLD-AT. The user's
  rule (B5 manual): "Programs written for TSB Neo that use its internal addresses need TSB Neo: type GO NEO, then load
  them again."
- With `U38_NEOCHECK=1` the harness still answers the warning with Y and runs all 44 scenarios from Ultra, as at the
  first B4 gate; old_at's intended golden (tests/golden/ultra/old_at, no LOAD lines after the switch) is used only
  there.

## B4.6: hardware test disk

tests/hw/ultra-hwtest.d64, version 1.2 (built by tests/hw/build.py from tests/hw/ultra-hwtest.bas and tests/hw/raster.a;
only this program on it, no ROM bytes). LOAD"ULTRA-HWTEST",8 and RUN right after the start-up screen. None of its
checks used the Neo-only check; 1.1 only added the D!POKE case (both bytes checked) and the title, 1.2 the shifted capitals of the
start-up screen (13 Dec).

- Machine lines: `VIDEO PAL, 312 LINES, 6569` (PAL/NTSC from $02A6; the highest raster line from a 26-byte probe in the
  tape buffer: 312 = 6569, 263 = 6567R8, 262 = 6567R56A), `KERNAL STOCK` / `KERNAL JIFFYDOS` (its name at $E47C).
- 11 checks, one PASS/FAIL line each: BASIC bytes 38911; the start-up screen's rows 1/3/4 (skipped if no longer on the
  screen); 8192 bytes of Ultra memory (no access before MEM RESERVE, 256 sampled bytes after); SYS into Ultra memory;
  ?ILLEGAL ULTRA ACCESS ERROR (7 cases: POKE, MEMPEEK, SYS, D!POKE beyond the reservation, POKE inside it, after MEM
  RESERVE 0, MEM RESERVE 9000 → ILLEGAL QUANTITY: 8 sub-cases with D!POKE 40959 beyond a reservation); PEEK reads the BASIC ROM; RAM under the KERNAL; TSB functions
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
within 0.1%, and identical after the review's removal of the check (B4's POKE/SYS path and the +8-cycle compare on other V2 statements do not show in these benchmarks);
variables after each run as in TSB Neo on all 7 [Certain, VICE].

## Matrix

One clean `tests/matrix.sh gate` per CRT after the review, all suites in the same run, on all 8 machines
(PAL/NTSC x KERNAL stock/JiffyDOS x 1541 DOS stock/JiffyDOS); `make test` green before it:

| CRT | demos | commands | core21 | Ultra tests (u38_spike, u38_ultra_ram, u38_b4, u38_hwtest) |
|---|---|---|---|---|
| build/u38_spike.crt (TSB Ultra) | 26/26 on 6 machines; 25/26 + 1 known on ntsc-jiffy-stock and pal-jiffy-jiffy; 18 needs TSB Neo (skipped) on each | 22/22 on all 8 | PASS on all 8 | PASS on all 8 |
| build/TSBneo.crt (released TSB Neo) | 44/44 on 4; 43/44 + 1 known on the 4 JiffyDOS-KERNAL machines | 22/22 on 4; 20/22 + 2 known on the 4 JiffyDOS-KERNAL machines | PASS on all 8 | PASS on all 8 |

Known differences, all from before B4: show_drives (ST=-128 bus timing under the JiffyDOS KERNAL, both CRTs; which
machines hit it varies from run to run) and, on TSB Neo only, MERGE without a device number under the JiffyDOS KERNAL
(D-2.0a, fixed in Ultra) [Certain, VICE].

u38_b4 on all 8 machines includes the review's LOAD case: LOAD"b4mc",8,1 to $A000 then SYS 40960 runs without error
(LOAD's reservation from the end address, stock and JiffyDOS KERNAL and 1541), POKE beyond it gives error 46, D!POKE
40959 beyond a reservation gives error 46, and the former Neo-only programs RUN in Ultra without a warning.
Logs: build/make_test.log, build/bench_b4r.txt, build/matrix_gate_b4r_ultra.txt, build/matrix_gate_b4r_neo.txt.

## Open items and risks

1. Real hardware: Kung Fu Flash on a SixtyClone (Kawari PAL, JiffyDOS KERNAL) passed on 13 Dec with test 1.1. Pending:
   EasyFlash 3; the colour of "ready." after FB64 exits, with the fix of 2 Jan, on the NTSC breadbin (that machine, 6567R8,
   stock KERNAL, passed test 1.2, the self-repair and the split screen on 2 Jan 2027). Commodore 64 Ultimate (PAL, stock KERNAL) passed on 26 Dec with test 1.2, SYS 64738 and
   RUN/STOP+RESTORE. No REU support (26 Dec).
2. The reserve command is provisional (`MEM RESERVE n`); the final keyword comes with the Ultra memory feature.
3. LOAD of a ,1 file opens it twice (start address first, file 127 reserved for that; an open file 127 of the program
   is left alone, the check is then skipped). A program with CMD output active would see CLRCHN reset it [Likely rare].
4. Old NTSC (6567R56A) split screen not clean in Ultra or Neo. Fafa's NTSC machine has the 6567R8, so this is not needed for it.
   On VICE's `oldntsc` u38_reset also finds colour RAM not 15 after resets (previous CRT too; not in the gate).
5. Always-visible RAM: 31 bytes free; bank 8: 3,864 bytes free, bank 1: 257 (production build, 2 Jan 2027).
6. The Neo-only check is pending (future release). When it comes back: its false-negative risk (above), and rule 1
   flags the literal 32768 ($8000, TSB Neo's start label) in any program without POKE 56 — strings.bas's `b>=32768`
   got the warning at the first B4 gate; exempting it changes nothing on the demo disk.
7. (Settled 30 Nov: NEW keeps the reservation.)
8. LOAD's reservation: a file ending above $C000 (start unknown) reserves nothing.
9. Ultra memory phase: a BASIC-ROM call helper for machine code in Ultra memory, RAM budget permitting (decision 3 of
   30 Nov).

## Reproduce

    make build && make test                       # incl. tests/u38_b4.py protect, the hardware-disk build check
    make test-neo-disk                            # REU programs with TSB Neo from disk, no cartridge
    make test-u38                                 # B4 tests PAL/NTSC, split screen, hardware test
    python3 tools/demo_capture.py check --crt build/u38_spike.crt -j 8    # demo scenarios from Ultra (Neo set: SKIP)
    U38_NEOCHECK=1 make -B build                  # the pending Neo-only check (then U38_NEOCHECK=1 for the tests)
    python3 tools/u38free.py build/u38/fl         # free bytes per flash bank and in always-visible RAM
    tests/matrix.sh gate build/u38_spike.crt      # full suites + Ultra tests on all 8 machines
    make bench-ultra                              # D4
