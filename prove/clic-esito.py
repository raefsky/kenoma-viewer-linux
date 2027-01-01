"""Mette insieme le parti: che cosa si poteva premere e non è stato premuto da nessuna."""
import glob
import json
import sys

u, visti, toccati = sys.argv[1], {}, set()
for p in sorted(glob.glob(f"{u}/clic*/elenco-*.json")):
    d = json.load(open(p))
    visti.update({tuple(v[:3]): v[3] for v in d["visti"]})
    toccati |= {tuple(v) for v in d["toccati"]}
m = sorted(k for k in visti if k not in toccati)
print(f"Comandi visti: {len(visti)}, premuti: {len(visti) - len(m)}")
for k in m:
    print("  MAI ", *k, f"[{visti[k]}]", sep="  ")
