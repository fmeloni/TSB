# TSB
Sources of the 1986 distribution of Tuned Simons' Basic

![TSB Start Screen](https://www.godot64.de/download/tsb_startscreen.gif "TSB Start Screen")

## Tuned Simons' BASIC

TSB is the attempt to provide a bug free and enhanced version of C64's well known Simons' BASIC. Almost
every main internal management routine and a whole bunch of commands have been debugged, shortened and
made stable for any use. Also, because of many left free spaces after that, quite a number of additional
commands could be implemented, so that in 1986 I had a real **new** Simons' BASIC I called **Tuned Simons'
BASIC**, TSB.

In 2019 I added a package of REU supporting commands and re-entered development of TSB. Had I tried to
leave TSB compatible to any extra software possibly written for Simons' BASIC in 1986, I now go for a
completely new TSB that only uses the known commands and their parameters but internally works on its
own which hopefully will provide faster performance.

Download TSB (on a zipped D64 file) from here: [TSB on a disk][TSB] or as a Magic Desk [cartridge file][tsbcrt] for use with emulators like VICE.

Visit the most elaborate documentation [of Simons' Basic][SB Docs] and [of TSB][TSB Docs] on German C64-Wiki.

Arndt Dettke

---
[TSB]: https://www.godot64.de/download/tsb.zip "file about 100 KB"
[tsbcrt]: https://www.godot64.de/german/downloads.htm#tsb "remove '.bin' in the names for use!"
[SB Docs]: https://www.c64-wiki.de/wiki/Simons_Basic
[TSB Docs]: https://www.c64-wiki.de/wiki/TSB

---
## TSB Ultra (branch tsb-ultra): test corpus

The TSB Ultra tests expect the TSB Neo 2.60.228 demo disk at `corpus/tsbneo_260228.d64`. It is `tsbneo.d64` from
the TSB download linked above ([tsb.zip][TSB], file dated 2026-02-28; SHA-1
`664c29d44e5c2f86ed183b77b2b399335d7c694b`), renamed. Disk images and ROMs under `corpus/` are never committed
(`.gitignore`). TSB Ultra notes for users: [additions/ultra38/user-notes.md](additions/ultra38/user-notes.md).
