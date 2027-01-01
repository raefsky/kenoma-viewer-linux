# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Mette insieme le parti: che cosa si poteva premere e non è stato premuto da nessuna."""
import glob
import json
import re
import sys

u, visti, toccati = sys.argv[1], {}, set()
for p in sorted(glob.glob(f"{u}/clic*/elenco-*.json")):
    d = json.load(open(p))
    visti.update({tuple(v[:3]): v[3] for v in d["visti"]})
    toccati |= {tuple(v) for v in d["toccati"]}
UGUALI = {"Avvia le # selezionate": "Avvia", "Mare": "Gita"}   # stesso comando con un altro nome
uguale = lambda k: (*k[:2], (lambda n: UGUALI.get(n, n))(re.sub(r"\d+", "#", k[2])))
fatti = {uguale(k) for k in toccati}
m = sorted(k for k in visti if k not in toccati and uguale(k) not in fatti)
print(f"Comandi visti: {len(visti)}, premuti: {len(visti) - len(m)}")
for k in m:
    print("  MAI ", *k, f"[{visti[k]}]", sep="  ")
