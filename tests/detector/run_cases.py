#!/usr/bin/env python3
"""Unit cases for tools/neodetect.py: programs are tokenized with tools/tsblist.crunch (TSB's tokenizer
mirrored; validated byte for byte against 1966 of 1967 corpus lines)."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
import neodetect, tsblist  # noqa: E402

words = tsblist.tsb_words(); tab = tsblist._tsb_table(); bad = 0
for c in json.load(open(os.path.join(HERE, "cases.json")))["cases"]:
    neodetect.set_target(c.get("target", "ultra51"))  # phase B1: rules per target
    hits = neodetect.scan(tsblist.make_prg(c["prg"], table=tab), words)
    got = sorted({h["rule"] for h in hits})
    ok = got == sorted(c["rules"]); bad += not ok
    print(("ok   " if ok else "FAIL ") + f"{c['id']:24} got {got} expected {sorted(c['rules'])}")
for c in json.load(open(os.path.join(HERE, "cases_ultra.json")))["cases"]:   # B4.4 target ultra
    r = neodetect.scan_ultra(tsblist.make_prg(c["prg"], table=tab))
    ok = r["neo"] == c["neo"]; bad += not ok
    print(("ok   " if ok else "FAIL ") + f"ultra {c['id']:22} got {'NEO' if r['neo'] else 'ultra'} expected "
          f"{'NEO' if c['neo'] else 'ultra'} {[(h[1], '$%04X' % h[2]) for h in r['hits']]}")
print(f"{bad} failing case(s)")
sys.exit(1 if bad else 0)
