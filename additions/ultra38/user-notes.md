# TSB Ultra — notes for users (draft; the user manual follows in B5)

TSB Ultra is Tuned Simons' BASIC (TSB Neo 2.60.228) on an EasyFlash cartridge, with the C64's own BASIC layout:
**38,911 bytes for your BASIC program plus 8K of Ultra memory** ($A000-$BFFF).

## Memory map

| Range | In TSB Ultra |
|---|---|
| $0801-$9FFF | BASIC program, variables, strings (38,911 bytes, as on a stock C64) |
| $A000-$BFFF | **Ultra memory**: RAM under the BASIC ROM (8192 bytes). Today: machine code you reserve; later: `&` variables |
| $C000-$CFFF | TSB's data and buffers at TSB Neo's addresses (as in TSB Neo) |
| $DF20-$DFFF | TSB Ultra's switching core (EasyFlash RAM); $DF00-$DF1F is unused |
| $FF40-$FFFF | TSB Ultra's core under the KERNAL: keep programs out of it |

## Ultra memory

- `MEM RESERVE n` reserves the first n bytes of $A000-$BFFF (0-8192) for machine code; `MEM RESERVE n` sets the
  reservation to exactly n bytes; only `MEM RESERVE 0` or a reset ends it. NEW, RUN, CLR and loading a BASIC program
  keep it. (Provisional keyword: the final one comes with the Ultra memory feature.)
- `LOAD"name",8,1` of a file that ends inside $A001-$C000 reserves $A000 up to its end automatically. LOAD only
  grows the reservation: a later file that ends lower leaves it as it is. A file that
  ends above $C000 reserves nothing (the C64 does not keep the start address of a load): use `MEM RESERVE`.
- `POKE`, `SYS`, `MEMPEEK` and `D!POKE` (both of its bytes) in $A000-$BFFF outside the reserved part stop with
  **?ILLEGAL ULTRA ACCESS ERROR** (error number 46, for `ON ERROR` / `ERRN`). `PEEK` is not checked: it reads the
  BASIC ROM there, as on a stock C64 (use `MEMPEEK` for the RAM). Machine code is not checked.
- `SYS` into the reserved part runs the RAM there with $01 = $36: the BASIC ROM is switched out. **Machine code in
  Ultra memory can call the KERNAL, but not BASIC ROM routines** ($A000-$BFFF is RAM while it runs).
- As on a stock C64, a `LOAD"name",8,1` typed in direct mode leaves BASIC's variable pointer at the file's end:
  string expressions then give ?OUT OF MEMORY until NEW. NEW keeps the reservation, so
  `LOAD"MC",8,1` / `NEW` / `SYS 40960` works.

## Resets

Power-on, the reset button, `COLD` and `SYS 64738` all restart TSB Ultra with its start-up screen. RUN/STOP+RESTORE keeps
the program and clears the screen. After each of them: border and background blue (6), text light grey (15), lower/upper
case, and C= + SHIFT locked (`PRINT CHR$(9)` unlocks it). Machine code that jumps to the KERNAL's reset ($FCE2) by itself
gives a stock C64; press the reset button to return.

## Programs that reset the C64's vectors (FB64 and others)

Some machine-code programs, such as the SD2IEC file browser **FB64**, put the KERNAL's vectors and screen colours back to
the stock C64's when they exit. TSB Ultra repairs itself: just before the next `ready.`, and at RUN, its own vectors and its look (blue
screen, light grey text, lower/upper case, C= + SHIFT locked) come back. The text on the screen stays.

- As in TSB Neo, TSB's own IRQ handler (`$0314`) is back at every `ready.`: an IRQ handler of your own works while your
  program runs and ends with it. Your own BRK, NMI, LOAD and SAVE vectors (`$0316`, `$0318`, `$0330`, `$0332`) stay.
- Colours and character set that you or a program chose stay, unless the C64's vectors were reset.
- If such a program is stopped with STOP or the STOP key, "break" and the first "ready." can still be light blue; what you
  type after them is not.
- If a program changes only the colours (the KERNAL's CINT, `SYS 65409`), press RUN/STOP+RESTORE.
- **Limit:** if a program also resets the BASIC vectors (`$0300-$030B`), TSB's commands are gone and Ultra cannot repair
  itself. **Press the reset button.** `SYS 64738` gives a stock C64 in that case.

## JiffyDOS

JiffyDOS's fast loading works. Its short commands (`@`, `/`, `↑`, `%`, `←`) do not, as in TSB Neo: TSB uses the BASIC
vectors JiffyDOS needs for them. They do no harm: `/name` and `↑name` give ?SYNTAX ERROR; `%name` and `@...` give ?NO PROC
ERROR, because TSB lets you call a procedure by its name alone and takes `%name` for one. Use `LOAD"name",8`,
`LOAD"name",8,1`, `DIR` and `DISK` instead.

## Programs written for TSB Neo

Programs written for TSB Neo that use its internal addresses need TSB Neo: type **GO NEO**, then load them again.
(`GO 64` gives a stock C64; the reset button returns to TSB Ultra.)

## REU

Ultra is a cartridge; for REU programs, load TSB Neo from disk with the REU attached. A real EasyFlash and an REU cannot be
used together (both answer at $DF00-$DFFF).
