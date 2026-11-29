#!/usr/bin/env python3
"""Debug aid: run a text program on a CRT (tokenized as in the command suite) and print the screen after N IRQs.
Usage: runbas.py <crt> <prog.bas> [irqs] [--keys TEXT]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vicemon, demo_capture  # noqa: E402

a = sys.argv[1:]
keys = a[a.index("--keys") + 1] if "--keys" in a else None
a = [x for i, x in enumerate(a) if x != "--keys" and (i == 0 or a[i - 1] != "--keys")]
crt, bas = a[0], a[1]
n = int(a[2]) if len(a) > 2 else 300
with vicemon.Vice(crt=crt, timeout=300) as v:
    demo_capture.inject_and_run(v, bas)
    if keys: v.frames(20); v.type(keys.replace("\\r", "\r"))
    v.frames(n)
    st = demo_capture.grab(v).extras()
    print(st.text()); print(st.vars)
