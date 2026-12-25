#!/usr/bin/env python3
"""Résout les dépendances des listes de paquets pouOS à partir de packagesite.yaml.
Usage: resolve.py packagesite.yaml liste1.txt [liste2.txt ...] > plan.json
"""
import json, sys

site = {}
with open(sys.argv[1]) as f:
    for line in f:
        p = json.loads(line)
        site[p["name"]] = p

wanted, missing = [], []
for lst in sys.argv[2:]:
    for line in open(lst):
        n = line.split("#")[0].strip()
        if not n:
            continue
        (wanted if n in site else missing).append(n)

seen, order = set(), []
def visit(n):
    if n in seen:
        return
    seen.add(n)
    for d in site[n].get("deps", {}):
        if d in site:
            visit(d)
        else:
            missing.append(f"{d} (dép. de {n})")
    order.append(n)

for n in wanted:
    visit(n)

pkgsize = sum(site[n]["pkgsize"] for n in order)
flatsize = sum(site[n]["flatsize"] for n in order)
print(json.dumps({
    "count": len(order),
    "pkgsize_mb": round(pkgsize / 1e6),
    "flatsize_mb": round(flatsize / 1e6),
    "missing": missing,
    "packages": [{"name": n, "version": site[n]["version"], "path": site[n]["repopath"],
                  "sum": site[n]["sum"], "flatsize": site[n]["flatsize"]} for n in order],
}, indent=1))
