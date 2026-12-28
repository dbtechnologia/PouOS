#!/usr/bin/env python3
"""injecte_rc.py ISO_UNIVERSELLE script chemin_dans_i386 [mode_octal] : ajoute un petit fichier à l'ISO i386 (partition GPT 3), sans
la reconstruire : données écrites dans le bourrage qui suit le volume, enregistrement ISO9660 + Rock Ridge ajouté au bloc final du
répertoire (espace libre), taille du volume agrandie. Idempotent (rien si le fichier existe). Ex. :
  injecte_rc.py pouos.iso overlay/xfce/usr/local/etc/rc.d/pou_kld32 /usr/local/etc/rc.d/pou_kld32 0555"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from combina import chercher, lire_bloc, both32, BLK, SECT
from injecte import partition3, Decale


class DecaleRW(Decale):
    def write(self, b): return self.f.write(b)


def main(iso, script, chemin, mode=0o555):
    contenu = open(script, "rb").read()
    dir_chemin, nom = chemin.rsplit("/", 1)
    with open(iso, "r+b") as f:
        deb, fin, nom_part = partition3(f)
        if not nom_part.startswith("pouos"):
            sys.exit(f"partition 3 inattendue : {nom_part!r}")
        base, taille_part = deb * SECT, (fin - deb + 1) * SECT
        g = DecaleRW(f, base)
        try:
            pos_rec, ext_old, tai_old = chercher(g, chemin)
        except SystemExit:
            pos_rec = None
        if pos_rec is not None:
            # fichier existant : identique -> rien ; sinon nouvel extent dans le bourrage, enregistrement repointé (local.lua, même procédé)
            g.seek(ext_old * BLK)
            if g.read(tai_old) == contenu:
                print("[pou] déjà présent et identique dans l'ISO i386 :", chemin)
                return
            vol = both32(80, lire_bloc(g, 16))
            nb = (len(contenu) + BLK - 1) // BLK
            zone = vol * BLK
            if zone + nb * BLK > taille_part:
                sys.exit("pas de place dans le bourrage de la partition 3")
            g.seek(zone)
            if g.read(nb * BLK).strip(b"\0"):
                sys.exit("bourrage non vide")
            g.seek(zone); g.write(contenu.ljust(nb * BLK, b"\0"))
            ext = zone // BLK
            f.seek(base + pos_rec + 2)
            f.write(struct.pack("<I", ext) + struct.pack(">I", ext) + struct.pack("<I", len(contenu)) + struct.pack(">I", len(contenu)))
            f.seek(base + 16 * BLK + 80); f.write(struct.pack("<I", vol + nb) + struct.pack(">I", vol + nb))
            f.flush()
            p2, e2, t2 = chercher(g, chemin)
            g.seek(e2 * BLK)
            assert (e2, t2) == (ext, len(contenu)) and g.read(t2) == contenu
            print(f"[pou] remplacé dans l'ISO i386 : {chemin} ({tai_old} -> {t2} o, extent {ext_old} -> {e2}) ; volume {vol} -> {vol + nb} blocs")
            return
        vol = both32(80, lire_bloc(g, 16))
        nb = (len(contenu) + BLK - 1) // BLK
        zone = vol * BLK
        if zone + nb * BLK > taille_part:
            sys.exit("pas de place dans le bourrage de la partition 3")
        g.seek(zone)
        if g.read(nb * BLK).strip(b"\0"):
            sys.exit("bourrage non vide")
        # répertoire cible : dernier bloc utilisé, enregistrement modèle = premier fichier ordinaire
        _, dext, dtai = chercher(g, dir_chemin)
        data = lire_bloc(g, dext, dtai // BLK)
        i, dernier, modele = 0, 0, None
        while i < len(data):
            ln = data[i]
            if ln == 0:
                i = (i // BLK + 1) * BLK
                continue
            r = data[i:i + ln]
            if modele is None and r[25] == 0 and r[32] > 1 and b"PX" in r[33:] and len(r) <= 140:
                su0 = 33 + r[32] + (1 if r[32] % 2 == 0 else 0)
                if r[su0:su0 + 2] == b"PX" and b"CE" not in r[su0:]:
                    modele = r
            dernier = i + ln
            i += ln
        iso_nom = nom.upper().replace(".", "_").encode()[:28] + b";1"
        lid = len(iso_nom)
        r = bytearray(modele[:33]) + iso_nom
        if lid % 2 == 0:
            r += b"\0"
        su0 = 33 + modele[32] + (1 if modele[32] % 2 == 0 else 0)
        su = modele[su0:]
        j = 0
        while j < len(su):
            sig, ln = su[j:j + 2], su[j + 2]
            if sig == b"PX":
                px = bytearray(su[j:j + ln])
                struct.pack_into("<I", px, 4, 0o100000 | mode); struct.pack_into(">I", px, 8, 0o100000 | mode)
                r += px
            elif sig == b"NM":
                r += b"NM" + bytes([5 + len(nom), 1, 0]) + nom.encode()
            elif sig in (b"TF",):
                r += su[j:j + ln]
            j += ln
        if len(r) % 2:
            r += b"\0"
        r[0] = len(r); r[25] = 0; r[32] = lid
        ext = zone // BLK
        struct.pack_into("<I", r, 2, ext); struct.pack_into(">I", r, 6, ext)
        struct.pack_into("<I", r, 10, len(contenu)); struct.pack_into(">I", r, 14, len(contenu))
        fin_blk = (((dernier - 1) // BLK) + 1) * BLK
        if fin_blk - dernier < len(r):
            sys.exit(f"répertoire {dir_chemin} plein")
        g.seek(zone); g.write(contenu.ljust(nb * BLK, b"\0"))
        g.seek(dext * BLK + dernier); g.write(bytes(r))
        g.seek(16 * BLK + 80); g.write(struct.pack("<I", vol + nb) + struct.pack(">I", vol + nb))
        f.flush()
        p, e2, t2 = chercher(g, chemin)
        g.seek(e2 * BLK)
        assert (e2, t2) == (ext, len(contenu)) and g.read(t2) == contenu
        print(f"[pou] ajouté à l'ISO i386 : {chemin} ({t2} o, extent {e2}, mode {mode:o}) ; volume {vol} -> {vol + nb} blocs")


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) not in (3, 4):
        sys.exit(__doc__)
    main(a[0], a[1], a[2], int(a[3], 8) if len(a) == 4 else 0o555)
