#!/usr/bin/env python3
# ============================================================
#  War in the North - Launch Fix (graphics card selection)
#  Author:  Imyala
#  Version: 0.3 (test build)
#  Home:    https://github.com/Imyala/LOTR-WITN-Legacy-Mod-Launch-Fix
#  Licensed under MIT. Copyright (c) 2026 Imyala.
#  Keep this header intact in forks and redistributions.
# ============================================================
"""Finds, in any build of witn.exe, the three addresses the test bench needs:
the card-choosing function, the settings check that builds the resolution
list, and the fix's routine (0 when the fix is not applied)."""
__author__ = 'Imyala'
__license__ = 'MIT'
__credits__ = ['Imyala']
import importlib.util, os, re, sys
here = os.path.dirname(os.path.abspath(__file__))
up = [p for p in (os.path.join(here, '..', 'witn_gpufix.py'), os.path.join(here, '..', '..', 'witn_gpufix.py'))
      if os.path.isfile(p)]
spec = importlib.util.spec_from_file_location('g', up[0])
g = importlib.util.module_from_spec(spec); spec.loader.exec_module(g)
x = g.Exe(open(sys.argv[1], 'rb').read()); t = x.text()
ch = [m.start() for m in re.finditer(re.escape(bytes.fromhex('4c8bdc55498dab68ffffff4881ec90010000488b05')), t)]
ck = [m.start() for m in re.finditer(re.escape(bytes.fromhex('48895c2408574881ec6001000033c0488bfa0f57c0488bd9')), t)]
assert len(ch) == 1 and len(ck) == 1, (ch, ck)
p = t.find(g.ROUTINE)
print('%x %x %x' % (x.tva + ch[0], x.tva + ck[0], (x.tva + p) if p >= 0 else 0))
