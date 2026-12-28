#!/usr/bin/env python3
"""Télécharge les paquets d'un plan (resolve.py) en parallèle.
Usage : download.py plan.json URL_DU_DEPOT dossier
"""
import concurrent.futures as cf, json, os, subprocess, sys, urllib.parse

plan, base, outdir = sys.argv[1:4]
pk = json.load(open(plan))["packages"]

def get(p):
    out = os.path.join(outdir, p["name"] + ".pkg")
    if os.path.exists(out) and os.path.getsize(out) > 0:
        return 0
    url = base + urllib.parse.quote(p["path"])
    return subprocess.run(["curl", "-sS", "--fail", "--retry", "3", "-o", out, url]).returncode

with cf.ThreadPoolExecutor(12) as ex:
    rc = list(ex.map(get, pk))
bad = [p["name"] for p, r in zip(pk, rc) if r]
if bad:
    sys.exit(f"[pou] échec du téléchargement : {' '.join(bad)}")
print(f"[pou] {len(pk)} paquets prêts")
