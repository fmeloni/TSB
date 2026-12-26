#!/usr/bin/env python3
"""Phase B2.2: pack the Ultra flash spike CRT from the flash build (tools/u38gen.py flash + ACME).

Usage: u38crt.py [--subtype 1] <builddir> <out.crt>
Bank map (EasyFlash, 8K chips):
  ROMH 0      Ultimax boot (additions/ultra38/ef_boot38.a)
  ROML 0-2    TSB Neo 2.60.228 launcher + image (as the v0.1 CRT): GO NEO
  ROMH 1-4    TSB parts A-D (each at $A000 + its thunks, data copies; common block at COMMON_AT)
  ROML 3      Ultra launcher (CBM80) with the $C000-$CFFF RAM image and the RAM core
  ROML 4      TSB Neo launcher that keeps the program (B4.3, the Neo-only warning's Y)
"""
import os, re, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mkcrt, u38gen  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAUNCH_BANK = u38gen.U38_LAUNCH_BANK
KEEP_BANK = 4         # B4.3: TSB Neo launcher that keeps the program (additions/easyflash/ef_launcher.a, NEO_KEEP)


def labels(p):
    d = {}
    for ln in open(p):
        m = re.match(r"\s*([A-Za-z_][\w.]*)\s*=\s*\$([0-9a-fA-F]+)", ln)
        if m: d[m.group(1)] = int(m.group(2), 16)
    return d


def main(a):
    subtype = 0
    if "--subtype" in a:      # 1: "REU-aware EasyFlash ($DF00-$DF1F not used)" (CRT header $1A, 1541 Ultimate docs). Unused since
                              # 26 Dec: Ultra does not support an REU, and the C64 Ultimate gave no transfers with it
        i = a.index("--subtype"); subtype = int(a[i + 1]); a = a[:i] + a[i + 2:]
    bd, out = a[0], a[1]
    L = labels(os.path.join(bd, "img.lbl"))
    import json
    u38gen.PARTS = [tuple(x) for x in json.load(open(os.path.join(bd, "parts.json")))]
    img = open(os.path.join(bd, "img.bin"), "rb").read()
    base = 0x0400                       # lowest real address in the plain output (common block)
    R = lambda real, n: img[real - base:real - base + n]
    common = R(0x0400, L["common_end"] - L["common_start"])
    romh = {}
    def ranges(k, base):      # (pseudo address, bytes) of each range of part k, checked to follow each other
        out, at, n = [], base, 0
        while "part%s_r%d" % (k, n) in L:
            real, ln = L["part%s_r%d" % (k, n)], L["part%s_r%d_end" % (k, n)] - L["part%s_r%d" % (k, n)]
            assert L["part%s_p%d" % (k, n)] == at and L["part%s_p%d_end" % (k, n)] == at + ln, (k, n)
            out.append((at, R(real, ln))); at += ln; n += 1
        assert at == L["part%s_end" % k], k
        return out
    for k, b in u38gen.part_keys():
        if not b: continue
        bank = bytearray(b"\xff" * 0x2000)
        for at, data in ranges(k, 0xA000): bank[at - 0xA000:at - 0xA000 + len(data)] = data
        n = L["part%s_end" % k] - 0xA000
        xs, xe = L["%s_x_start" % k], L["%s_x_end" % k]
        assert xs == 0xA000 + n, (k, hex(xs), n)
        bank[xs - 0xA000:xe - 0xA000] = R(L["%s_x_real" % k], xe - xs)
        bank[u38gen.COMMON_AT - 0xA000:u38gen.COMMON_AT - 0xA000 + len(common)] = common
        romh[b] = bytes(bank)
    # RAM image $C000-$CFFF: TSB Neo's data; its former code areas are free ($CC00-$CFFA: MEM screen and extensions)
    # or hold Ultra's RAM code: part S and the helpers at $C750-$C9CE
    ram = bytearray(R(0xC000, 0x1000))
    ram[0x750:0x9CF] = bytes(0x9CF - 0x750); ram[0xC00:0xFFB] = bytes(0xFFB - 0xC00)
    for at, data in ranges("S", u38gen.U38_C7_AT): ram[at - 0xC000:at - 0xC000 + len(data)] = data
    nc = L["c7_end"] - L["c7_start"]
    ram[L["c7_start"] - 0xC000:L["c7_start"] - 0xC000 + nc] = R(0x0E00, nc)
    open(os.path.join(bd, "ram_c000.bin"), "wb").write(bytes(ram))
    df = R(0x0C00, L["u38_df_end"] - L["u38_df_image"]); ff = R(L["u38_ff_image"], L["u38_ff_end"] - L["u38_ff_image"])
    # the REU decodes A0-A4 only: copying the core to $df20+ writes its command register at $df21, $df41, ...;
    # a byte with bits 7 and 4 set there would start a DMA during the copy (the launcher resets the registers after)
    base = L["u38_df_base"]
    bad = ["$%04X=$%02X" % (base + i, b) for i, b in enumerate(df) if (base + i) & 0x1F == 1 and b & 0x90 == 0x90]
    if bad: raise SystemExit("u38crt: RAM core byte would start an REU DMA when copied: " + ", ".join(bad))
    open(os.path.join(bd, "df.bin"), "wb").write(df); open(os.path.join(bd, "ff.bin"), "wb").write(ff)
    acme = os.environ.get("ACME", "acme")
    ad = os.path.join(ROOT, "additions/ultra38")
    subprocess.check_call([acme, "-f", "plain", "-DU38_BEFCOLD=%d" % L["befcold"], "-DU38_DF_AT=%d" % base, "-DU38_DF_LEN=%d" % len(df),
                           "-DU38_FF_LEN=%d" % len(ff), "-o", os.path.abspath(os.path.join(bd, "launcher.bin")),
                           os.path.join(ad, "u38_launcher.a")], cwd=bd)   # (its !bin images are in bd)
    subprocess.check_call([acme, "-f", "plain", "-DU38_LAUNCH_BANK=%d" % LAUNCH_BANK, "-o",
                           os.path.abspath(os.path.join(bd, "boot.bin")), "ef_boot38.a"], cwd=ad)
    roml_neo = open(os.path.join(ROOT, "build/ef_roml.bin"), "rb").read()
    roml = {i // 0x2000: roml_neo[i:i + 0x2000] for i in range(0, len(roml_neo), 0x2000)}
    assert max(roml) < LAUNCH_BANK
    roml[LAUNCH_BANK] = open(os.path.join(bd, "launcher.bin"), "rb").read()
    # B4.3: ROML bank 4 = the v0.1 launcher built with NEO_KEEP (switch to TSB Neo keeping the program); only with the
    # Neo-only check (U38_NEOCHECK=1; pending, future release: Fafa 30 Nov)
    if u38gen.NEOCHECK:
        lr, ln = labels(os.path.join(ROOT, "build/ef_roml.lbl")), labels(os.path.join(ROOT, "build/tsbneo_disk.lbl"))
        subprocess.check_call([acme, "-f", "plain", "-DNEO_KEEP=1", "-DNEO_MAINPRG=%d" % lr["mainprg"],
                               "-DNEO_DSCBMOUT=%d" % ln["dscbmout"], "-o", os.path.abspath(os.path.join(bd, "neo_keep.bin")),
                               "-l", os.path.abspath(os.path.join(bd, "neo_keep.lbl")), "ef_launcher.a"],
                              cwd=os.path.join(ROOT, "additions/easyflash"))
        roml[KEEP_BANK] = open(os.path.join(bd, "neo_keep.bin"), "rb").read()
    romh[0] = open(os.path.join(bd, "boot.bin"), "rb").read()
    roml = {k: v + b"\xff" * (0x2000 - len(v)) for k, v in roml.items()}
    assert all(len(v) == 0x2000 for v in list(roml.values()) + list(romh.values())), [(k, len(v)) for k, v in romh.items()]
    open(out, "wb").write(mkcrt.easyflash("TSB ULTRA", roml, romh, subtype))
    print(f"{out}: ROML banks {sorted(roml)}, ROMH banks {sorted(romh)}; common block {len(common)} bytes at "
          f"${u38gen.COMMON_AT:04X}; RAM core {len(df)}+{len(ff)} bytes (${base:04X}){'; subtype %d' % subtype if subtype else ''}")


if __name__ == "__main__":
    main(sys.argv[1:])
