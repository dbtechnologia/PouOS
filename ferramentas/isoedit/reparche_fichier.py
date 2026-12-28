#!/usr/bin/env python3
"""reparche_fichier.py ISO chemin ancien nouveau : dans l'ISO amd64 (ou universelle), remplace UNE occurrence du texte `ancien` par `nouveau`
dans le fichier `chemin` (contenu relu depuis l'ISO elle-même : rien d'autre ne change). Nouvel extent après la fin du volume ISO9660
(agrandi), enregistrement repointé (même procédé que reparche.py)."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from combina import chercher, lire_bloc, both32, BLK
iso, chemin, ancien, nouveau = sys.argv[1:5]
with open(iso, "r+b") as f:
    pos, ext, tai = chercher(f, chemin)
    f.seek(ext * BLK); data = f.read(tai)
    a, n = ancien.encode(), nouveau.encode()
    if n in data and a not in data:
        print("déjà appliqué :", chemin); sys.exit(0)
    assert data.count(a) == 1, f"{data.count(a)} occurrences de l'ancien texte"
    nouv = data.replace(a, n)
    nb = (len(nouv) + BLK - 1) // BLK
    vol = both32(80, lire_bloc(f, 16)); deb = vol * BLK
    f.seek(deb); assert not f.read(nb * BLK).strip(b"\0"), "zone non vide"
    f.seek(deb); f.write(nouv.ljust(nb * BLK, b"\0"))
    f.seek(pos + 2); f.write(struct.pack("<I", vol) + struct.pack(">I", vol) + struct.pack("<I", len(nouv)) + struct.pack(">I", len(nouv)))
    f.seek(16 * BLK + 80); f.write(struct.pack("<I", vol + nb) + struct.pack(">I", vol + nb))
    f.flush()
    p2, e2, t2 = chercher(f, chemin); f.seek(e2 * BLK)
    assert (e2, t2) == (vol, len(nouv)) and f.read(t2) == nouv
print(f"{chemin} : {tai} -> {len(nouv)} o, extent {ext} -> {vol} ; volume {vol} -> {vol + nb}")
