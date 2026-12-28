#!/usr/bin/env python3
"""reparche.py ISO_UNIVERSELLE local.lua : remplace de nouveau /boot/lua/local.lua dans l'ISO universelle (nouvel extent juste
après la fin du volume ISO9660, volume agrandi). Sert aux essais ; la ISO finale est faite par combina.py."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from combina import chercher, lire_bloc, both32, BLK
iso, lua = sys.argv[1:3]
nouv = open(lua, "rb").read(); nb = (len(nouv) + BLK - 1) // BLK
with open(iso, "r+b") as f:
    vol = both32(80, lire_bloc(f, 16)); deb = vol * BLK
    pos, ext, tai = chercher(f, "/boot/lua/local.lua")
    f.seek(deb); assert not f.read(nb * BLK).strip(b"\0"), "zone non vide"
    f.seek(deb); f.write(nouv.ljust(nb * BLK, b"\0"))
    f.seek(pos + 2); f.write(struct.pack("<I", vol) + struct.pack(">I", vol) + struct.pack("<I", len(nouv)) + struct.pack(">I", len(nouv)))
    f.seek(16 * BLK + 80); f.write(struct.pack("<I", vol + nb) + struct.pack(">I", vol + nb))
print("local.lua ->", vol, len(nouv), "o ; volume", vol + nb)
