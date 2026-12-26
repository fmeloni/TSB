# TSB Ultra tools

- VICE: 3.10 in build/vice-3.10 (extracted on first use), private config in build/vice-home; see `vicemon.py` find_vice / vice_env.
- `setup-linux.sh` builds ACME, xa65, flex and a headless VICE `x64sc` on Linux (about 5 minutes).
- `run_crt.sh` boots a cartridge headless, dumps `$0000-$07FF` and prints the screen plus BASIC pointers.
- `vicemon.py` drives x64sc through its binary monitor (frames, keys, held keys, memory, screenshots).
- `demo_capture.py` runs the scenarios in `tests/demos.json` (demos) and `tests/commands.json` (command suite)
  and captures/checks `tests/golden/` and `tests/golden/commands/`.
- `tsblist.py` lists TSB/Simons' BASIC programs from a D64 using TSB's own keyword table; `crunch()`/`make_prg()`
  tokenize text exactly like TSB Neo (its tokenizer, then V2 CRUNCH); `ultra=True` applies Ultra's fix
  (reports/1.5-tokenizer-collisions.md).
- `neodetect.py` is the Neo-only detector (rules N1-N6, `--load` for the LOAD,8,1 check, reports/1.3-detector.md).
- `mkcrt.py` writes and dumps EasyFlash CRTs (reports/1.4-easyflash-crt.md).
- `cmd_coverage.py` counts which TSB and V2 keywords the command suite exercises.
- `scr.py` turns a dump into text.

Machine options (all VICE-based tools): `--video pal|ntsc`, `--kernal stock|jiffy`, `--dos stock|jiffy` on
`vicemon.py run` and `demo_capture.py`, or the env variables `C64_VIDEO`, `C64_KERNAL`, `C64_DOS` (also for
`run_crt.sh`). Default pal/stock/stock, the machine all goldens were captured on. `jiffy` uses
`corpus/roms/JiffyDOS_C64/JiffyDOS_C64_6.01.bin` (VICE `-kernal`) and `corpus/roms/JiffyDOS_1541/JiffyDOS_1541-II_6.00.bin`
(VICE `-dos1541`, drive type stays 1541 with true-drive emulation); override with `JIFFY_KERNAL` / `JIFFY_DOS`.
`tests/matrix.sh change|gate|disk|oldntsc [crt]` runs the 8 machines (reports/2.0-machine-matrix.md).

Determinism: `vicemon.Vice` starts VICE with `-raminitrandomchance 0 -seed 1` (no random bits in power-on RAM), and
`Vice.type()` writes keys into the KERNAL buffer ($0277/$C6) itself at KERNAL IRQ entries instead of using VICE's
keyboard feed, so runs give the same result under any host load (`tests/stress_typing.sh`). `demo_capture.py
--repeat N` runs each selected scenario N times. (`run_demo.sh` is a manual tool and still uses VICE's `-keybuf`.)

Phase B1 (Ultra design, reports/B1-ultra38-design.md): `neoinventory.py <acme report>` lists what TSB Neo's code
does that a flash layout must handle (ROM calls, $01 writes, writes into its own code, pointer accesses, cross-region
calls); `neoprofile.py bench.bas ...` counts those events on Neo while a program runs (VICE checkpoints that don't
stop the CPU; $A000-$BFFF ones only count with the BASIC ROM switched out); `ultra38model.py` turns the counts into a
slowdown prediction for the two layouts. `make bench` runs all three on tests/bench/. `neodetect.py --target ultra38`
applies the Ultra detector rules.

Phase B2 (Ultra spikes, reports/B2-spike.md): `u38gen.py b21|flash <dir>` rewrites TSB Neo's source so every
crossing goes through the Ultra stubs of `additions/ultra38/core38.a` (`b21`: TSB Neo stays in RAM at its own
addresses, the B2.1 speed spike; `flash`: six ROMH banks plus the $C000 RAM part, the B2.2 flash spike); `u38crt.py`
packs the flash spike CRT; `u38bench.py` times programs cycle-exactly (CIA 2 as a 32-bit counter) and counts stub
events; `u38demotime.py` times corpus demos until their golden appears; `u38compare.py` prints the report tables;
`u38stubcost.py` measures single stub paths; `trace38.py` / `trace38f.py` single-step a spike and show where it went
wrong. `make bench38` runs the timings; `make test-u38` and `tests/matrix.sh spike38` the flash spike tests.

Phase B3 (TSB Ultra port, reports/B3-port.md): `u38gen.py flash` now builds the full Ultra (9 ROMH banks, helper
and table copies, overlay patches); `u38b3table.py` prints the D4 table (`make bench-ultra`); `runbas.py <crt> <bas>`
runs a program and prints the screen; `hang38.py` samples where a hung program is (PC, bank, port); `where38.py
<builddir> <bank> <$addr>` maps a flash address to its source line; `ovrefs.py <prg>` lists an overlay's or
extension's references into TSB Neo's code; `dis65.py <prg> <$from> <$to>` is a tiny disassembler.

Phase B4 (TSB Ultra features, reports/B4-ultra-features.md): `neodetect.py --target ultra` is the model of Ultra's
Neo-only check (the same byte walk as the 6502 code in additions/ultra38/b4.a; `neolabels.py` holds TSB Neo's addresses
for both); `u38crt.py --subtype N` sets the CRT header subtype (unused since 26 Dec); `demo_capture.py` answers Ultra's Neo-only warning with Y
and follows the run into TSB Neo. Tests: tests/u38_b4.py (detector cases on the 6502, protection, switch, LOAD
warning), tests/u38_hsg_split.py (split-screen picture, PAL/NTSC), tests/u38_hwtest.py with tests/hw/build.py (the
real-hardware test disk tests/hw/ultra-hwtest.d64). Since 30 Nov the Neo-only check is pending: it is built, run by
the harness and tested only with `U38_NEOCHECK=1` in the environment (`U38_NEOCHECK=1 make -B build`); without it
`demo_capture.py` reports the Neo-set programs on Ultra CRTs as SKIP "needs TSB Neo". Scenarios
with an REU are SKIP "needs REU: TSB Neo from disk" on Ultra CRTs; `demo_capture.py --disk-boot` runs scenarios with no
cartridge and TSB Neo loaded from its disk (`tests/neo_disk_reu.sh`, `make test-neo-disk`). `u38free.py DIR` prints the free
bytes per flash bank and in the always-visible RAM helpers of a flash build.

C64 ROMs are not in this repo. Set `VICE_DATA` to a folder with `C64/` and `DRIVES/`
holding the ROM files from a VICE install (for example `share/vice` of VICE 3.10).

    tools/setup-linux.sh && export PATH=$HOME/tsbtools/bin:$PATH
    cp /path/to/TSBneo.crt build/ && make test
