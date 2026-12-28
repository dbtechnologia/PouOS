#!/usr/bin/env python3
"""fatias.py ISO : sha256 de chaque tranche (plan de la livraison précédente : 30 tranches fixes, la 31e va jusqu'à la fin)"""
import hashlib, os, sys, json
M = 1 << 20
BRUT = [700,350,700,700,350,700,350,350,700,700,700,700,700,700,350,175,350,700,175,175,175,175,175,175,175,175,175,175,175,175]
iso = sys.argv[1]
tam = os.path.getsize(iso)
off = 0; out = []
with open(iso, 'rb') as f:
    for i in range(len(BRUT) + 1):
        n = BRUT[i] * M if i < len(BRUT) else tam - off
        n = min(n, tam - off)
        h = hashlib.sha256(); rest = n; f.seek(off)
        while rest > 0:
            b = f.read(min(rest, 64 * M)); h.update(b); rest -= len(b)
        out.append({"i": i, "off": off, "len": n, "sha": h.hexdigest()})
        off += n
        if off >= tam: break
json.dump(out, sys.stdout)
