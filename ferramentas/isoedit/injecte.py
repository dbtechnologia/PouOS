#!/usr/bin/env python3
"""injecte.py ISO_UNIVERSELLE : rend le noyau i386 (partition GPT 3) lisible par le chargeur 64 bits.

Le chargeur FreeBSD voit un disque dont le premier secteur utile est un ISO9660 comme « disk0: ISO9660 » entier : il ne lit pas
les partitions GPT (disk0pN:). Il sait en revanche lire les DONNÉES d'un fichier à n'importe quelle distance. On ajoute donc, dans le
répertoire /boot/lua de l'ISO amd64 (bloc final, espace libre), un enregistrement ISO9660 + Rock Ridge « kernel386 » dont l'extent
désigne directement le noyau i386 déjà écrit dans la partition 3 (bloc absolu = début de partition / 2048 + extent dans l'ISO i386).
Idempotent. Usage : injecte.py ISO [--verifier]"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from combina import chercher, lire_bloc, both32, BLK, SECT, ENT_SZ

NOM = b"kernel386"
ISO_NOM = b"KERNEL386;1"
CHEMIN_I386 = "/boot/kernel/kernel"


class Decale:
    """fichier vu à partir d'un décalage (la partition 3)"""
    def __init__(self, f, off): self.f, self.off = f, off
    def seek(self, n): self.f.seek(self.off + n)
    def read(self, n): return self.f.read(n)


def partition3(f):
    f.seek(2 * SECT + 2 * ENT_SZ)
    e = f.read(ENT_SZ)
    if e[:16] == b"\0" * 16:
        sys.exit("pas de partition GPT 3 (ISO non combinée)")
    deb = struct.unpack_from("<Q", e, 32)[0]
    fin = struct.unpack_from("<Q", e, 40)[0]
    nom = e[56:128].decode("utf-16-le").rstrip("\0")
    return deb, fin, nom


def enreg(ext, taille, modele):
    """enregistrement de répertoire (modèle = enregistrement de local.lua : dates, PX, TF)"""
    lid = modele[32]
    deb = 33 + lid + (1 if lid % 2 == 0 else 0)
    su = modele[deb:]
    nouv_su = b""
    i = 0
    while i < len(su):
        sig, ln = su[i:i + 2], su[i + 2]
        if sig == b"NM":
            nouv_su += b"NM" + bytes([5 + len(NOM), 1, 0]) + NOM
        else:
            nouv_su += su[i:i + ln]
        i += ln
    r = bytearray(modele[:33])
    r += ISO_NOM
    if len(ISO_NOM) % 2 == 0:
        r += b"\0"
    r += nouv_su
    if len(r) % 2:
        r += b"\0"
    r[0] = len(r)
    r[1] = 0
    struct.pack_into("<I", r, 2, ext); struct.pack_into(">I", r, 6, ext)
    struct.pack_into("<I", r, 10, taille); struct.pack_into(">I", r, 14, taille)
    r[25] = 0                         # fichier ordinaire, pas de suite
    r[32] = len(ISO_NOM)
    return bytes(r)


def main(iso, verifier=False):
    with open(iso, "r+b") as f:
        deb, fin, nom = partition3(f)
        if not nom.startswith("pouos"):
            sys.exit(f"partition 3 inattendue : {nom!r}")
        base = deb * SECT
        assert base % BLK == 0
        _, ext386, tai386 = chercher(Decale(f, base), CHEMIN_I386)
        absolu = base // BLK + ext386
        print(f"[pou] noyau i386 : partition 3 @ {base} ; extent {ext386} -> bloc absolu {absolu} ; {tai386} o")
        f.seek(absolu * BLK)
        assert f.read(4) == b"\x7fELF", "l'extent calculé ne désigne pas un ELF"
        # modèle d'enregistrement
        _, ext_lua, tai_lua = chercher(f, "/boot/lua/local.lua")
        pos_lua, _, _ = chercher(f, "/boot/lua/local.lua")
        f.seek(pos_lua)
        modele = f.read(f.read(1)[0] if False else 255)
        modele = modele[:modele[0]]
        # répertoire /boot/lua
        _, dext, dtai = chercher(f, "/boot/lua")
        data = lire_bloc(f, dext, dtai // BLK)
        i, dernier = 0, None
        existant = None
        while i < len(data):
            ln = data[i]
            if ln == 0:
                i = (i // BLK + 1) * BLK
                continue
            r = data[i:i + ln]
            lid = r[32]
            deb_su = 33 + lid + (1 if lid % 2 == 0 else 0)
            if NOM in r[deb_su:]:
                existant = i
            dernier = i + ln
            i += ln
        rec = enreg(absolu, tai386, modele)
        if existant is not None:
            pos = dext * BLK + existant
            print("[pou] enregistrement déjà présent : mis à jour")
            f.seek(pos); f.write(rec if data[existant] == len(rec) else sys.exit("longueur différente"))
        else:
            blk_fin = dernier // BLK if dernier % BLK else dernier // BLK - 1
            fin_blk = (blk_fin + 1) * BLK
            # espace libre dans le dernier bloc utilisé
            libre = fin_blk - dernier
            if libre < len(rec):
                sys.exit(f"pas de place dans /boot/lua (libre {libre} o, il faut {len(rec)} o)")
            f.seek(dext * BLK + dernier); f.write(rec)
            print(f"[pou] enregistrement ajouté à /boot/lua (offset {dernier}, {len(rec)} o, libre {libre} o)")
        f.flush()
        # contrôle : relecture par le même parcours que celui du chargeur
        p, e2, t2 = chercher(f, "/boot/lua/kernel386")
        assert (e2, t2) == (absolu, tai386), (e2, t2)
        f.seek(e2 * BLK); assert f.read(4) == b"\x7fELF"
        print("[pou] /boot/lua/kernel386 relu : extent", e2, "taille", t2, "ELF ok")


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    if len(a) != 1:
        sys.exit(__doc__)
    main(a[0])
