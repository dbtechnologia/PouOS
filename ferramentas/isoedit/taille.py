#!/usr/bin/env python3
"""Taille totale (Kio) des fichiers d'une racine, liens exclus."""
import os, sys
total = 0
for d, _, fs in os.walk(sys.argv[1]):
    for f in fs:
        p = os.path.join(d, f)
        if not os.path.islink(p):
            total += os.lstat(p).st_size
print(total // 1024)
