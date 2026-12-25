#!/usr/bin/env python3
"""isodump.py ISO EDITION DIR DEST [--noms] : copie récursive d'un répertoire de l'ISO (--noms : fichiers vides)"""
import os, sys, importlib.machinery
g = importlib.machinery.SourceFileLoader("ie", "/home/claude/pou-build/tools/isoedit.py").load_module()
iso, ed, d, dest = sys.argv[1:5]; noms = "--noms" in sys.argv
f = open(iso, "rb"); z = g.Zone(f); v = z.v386 if ed == "i386" else g.Vue(f, 0)
lr = g._LecteurRM(v); n = 0
def walk(ext, taille, local):
    global n
    os.makedirs(local, exist_ok=True)
    data = v.lire(ext, (taille + 2047) // 2048)[:taille]
    for i, r in g.entrees(data):
        if r[32] == 1 and r[33] in (0, 1): continue
        nom = g.nom_rec(lr, r); e2, t2 = g.both32(2, r), g.both32(10, r)
        if r[25] & 2: walk(e2, t2, os.path.join(local, nom))
        else:
            open(os.path.join(local, nom), "wb").write(b"" if noms else v.lire(e2, (t2 + 2047) // 2048)[:t2]); n += 1
res, _ = g.trouver(v, d); walk(res[2], res[3], dest); print(ed, d, n, "fichiers")
