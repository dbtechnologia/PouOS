#!/usr/bin/env python3
"""isoedit.py — modifie l'ISO UNIVERSELLE de pouOS sur place, sans la reconstruire.

  isoedit.py ISO agrandir MIO                      agrandit l'image de MIO Mio (fin de la partition 3 repoussée, GPT de
                                                   secours déplacée) : place pour de nouveaux fichiers
  isoedit.py ISO poser amd64|i386 CHEMIN LOCAL [MODE]
                                                   remplace le fichier CHEMIN de l'édition par LOCAL, ou l'ajoute s'il
                                                   n'existe pas (répertoire parent existant). MODE octal (défaut : celui
                                                   du fichier remplacé, sinon 0644).

Zone de données : fin du volume i386 .. fin de la partition 3 (taille du volume i386 agrandie à chaque ajout, pour que
rien ne s'y superpose ensuite). Pour l'édition 64 bits, l'extent pointe directement dans cette zone (bloc absolu) : la
racine 64 bits est montée sur le disque entier (cd9660:/dev/<disque>), qui voit donc ces blocs. Rien n'est jamais écrit
hors de la partition 3 : la partition persistante, créée après la dernière partition, ne peut pas recouvrir ces données.
Si le bloc final du répertoire parent n'a plus de place, le répertoire est recopié dans la zone avec un bloc de plus
(enregistrement du parent, « . » et les « .. » des sous-répertoires repointés)."""
import os, struct, sys, zlib, uuid
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from combina import lire_bloc, both32, rm_nom, BLK, SECT, ENT_SZ

N_ENT = 128
JOURNAL = os.environ.get("POU_JOURNAL", "")          # fichier d'annulation : (position, anciens octets) avant chaque écriture


def noter(f, pos, n):
    if not JOURNAL:
        return
    import pickle
    cur = f.tell(); f.seek(pos); old = f.read(n); f.seek(cur)
    with open(JOURNAL, "ab") as j:
        pickle.dump((pos, old, os.path.getsize(f.name)), j)


def annuler(iso):
    import pickle
    ent = []
    with open(JOURNAL, "rb") as j:
        while True:
            try:
                ent.append(pickle.load(j))
            except EOFError:
                break
    with open(iso, "r+b") as f:
        for pos, old, taille in reversed(ent):
            f.seek(pos); f.write(old)
        if ent:
            f.truncate(ent[0][2])
    print(f"[pou] {len(ent)} écritures annulées")


def b32(v):
    return struct.pack("<I", v) + struct.pack(">I", v)


class Vue:
    """une édition : fichier vu à partir d'un décalage"""
    def __init__(self, f, off):
        self.f, self.off = f, off

    def lire(self, bloc, nb=1):
        self.f.seek(self.off + bloc * BLK)
        return self.f.read(nb * BLK)

    def ecrire(self, octet, data):
        noter(self.f, self.off + octet, len(data))
        self.f.seek(self.off + octet)
        self.f.write(data)


def gpt(f):
    f.seek(SECT)
    h = bytearray(f.read(92))
    assert h[:8] == b"EFI PART", "pas de GPT"
    lba_ent = struct.unpack_from("<Q", h, 72)[0]
    f.seek(lba_ent * SECT)
    ent = bytearray(f.read(N_ENT * ENT_SZ))
    return h, ent


def part3(f):
    _, ent = gpt(f)
    e = ent[2 * ENT_SZ:3 * ENT_SZ]
    deb, fin = struct.unpack_from("<QQ", e, 32)
    nom = e[56:128].decode("utf-16-le").rstrip("\0")
    assert nom.startswith("pouos"), nom
    return deb, fin


def crc_h(h):
    h = bytearray(h)
    struct.pack_into("<I", h, 16, 0)
    return zlib.crc32(bytes(h[:struct.unpack_from("<I", h, 12)[0]])) & 0xFFFFFFFF


def agrandir(iso, mio):
    with open(iso, "r+b") as f:
        h, ent = gpt(f)
        taille = os.path.getsize(iso)
        ancien_dernier = taille // SECT - 1
        assert struct.unpack_from("<Q", h, 32)[0] == ancien_dernier, "GPT de secours pas en fin d'image"
        ajout = mio * (1 << 20) // SECT
        nouveau_dernier = ancien_dernier + ajout
        deb, fin = struct.unpack_from("<QQ", ent, 2 * ENT_SZ + 32)
        n_ent_sect = N_ENT * ENT_SZ // SECT
        # la partition 3 s'étend jusqu'avant la nouvelle table de secours
        nouvelle_fin = nouveau_dernier - n_ent_sect - 1
        struct.pack_into("<Q", ent, 2 * ENT_SZ + 40, nouvelle_fin)
        crc_ent = zlib.crc32(bytes(ent)) & 0xFFFFFFFF
        # effacer l'ancienne GPT de secours (devient de la place dans la partition 3)
        noter(f, 0, 64 * SECT); noter(f, (ancien_dernier - n_ent_sect) * SECT, (n_ent_sect + 1) * SECT)
        f.seek((ancien_dernier - n_ent_sect) * SECT); f.write(b"\0" * ((n_ent_sect + 1) * SECT))
        f.truncate((nouveau_dernier + 1) * SECT)
        # en-tête primaire
        struct.pack_into("<Q", h, 32, nouveau_dernier)               # LBA de secours
        struct.pack_into("<Q", h, 48, nouveau_dernier - n_ent_sect - 1)  # dernier LBA utilisable
        struct.pack_into("<I", h, 88, crc_ent)
        struct.pack_into("<I", h, 16, crc_h(h))
        f.seek(SECT); f.write(h)
        f.seek(2 * SECT); f.write(ent)
        # secours
        hb = bytearray(h)
        struct.pack_into("<Q", hb, 24, nouveau_dernier)
        struct.pack_into("<Q", hb, 32, 1)
        struct.pack_into("<Q", hb, 72, nouveau_dernier - n_ent_sect)
        struct.pack_into("<I", hb, 16, crc_h(hb))
        f.seek((nouveau_dernier - n_ent_sect) * SECT); f.write(ent)
        f.seek(nouveau_dernier * SECT); f.write(hb)
        # MBR protecteur
        f.seek(446); mbr = bytearray(f.read(64))
        for i in range(4):
            if mbr[i * 16 + 4] == 0xEE:
                struct.pack_into("<I", mbr, i * 16 + 12, min(nouveau_dernier, 0xFFFFFFFF))
        f.seek(446); f.write(mbr)
        f.flush()
    print(f"[pou] image agrandie de {mio} Mio ; partition 3 : fin {fin} -> {nouvelle_fin}")


# --------------------------------------------------------------------------- ISO9660
def entrees(data):
    """(position, enregistrement) des entrées d'un répertoire"""
    i = 0
    while i < len(data):
        ln = data[i]
        if ln == 0:
            i = (i // BLK + 1) * BLK
            continue
        yield i, data[i:i + ln]
        i += ln


def nom_rec(v, rec):
    lid = rec[32]
    ident = rec[33:33 + lid]
    su = rec[33 + lid + (1 if lid % 2 == 0 else 0):]
    nm = rm_nom(v, su) if su else None
    if ident in (b"\0", b"\1"):
        return ident.decode("latin-1")
    return (nm if nm is not None else ident.split(b";")[0]).decode("utf-8", "replace")


class _LecteurRM:
    """rm_nom() de combina lit les continuations CE via f.seek/f.read en blocs relatifs à la vue"""
    def __init__(self, v): self.v = v
    def seek(self, n): self.v.f.seek(self.v.off + n)
    def read(self, n): return self.v.f.read(n)


def racine(v):
    pvd = v.lire(16)
    assert pvd[1:6] == b"CD001"
    r = pvd[156:190]
    return both32(2, r), both32(10, r)


def trouver(v, chemin):
    """(pos absolue dans la vue de l'enregistrement, enregistrement, extent, taille, pos du parent, parent ext, parent taille)"""
    ext, taille = racine(v)
    pos, rec = 156 + 16 * BLK, None
    parent = (None, None, None)
    lr = _LecteurRM(v)
    for nom in [p for p in chemin.split("/") if p]:
        data = v.lire(ext, (taille + BLK - 1) // BLK)[:taille]
        trouve = None
        for i, r in entrees(data):
            if nom_rec(lr, r) == nom:
                trouve = (i, r); break
        if trouve is None:
            return None, (pos, ext, taille)
        parent = (pos, ext, taille)
        pos = ext * BLK + trouve[0]
        rec = trouve[1]
        ext, taille = both32(2, rec), both32(10, rec)
    return (pos, rec, ext, taille), parent


class Zone:
    """allocation dans la partition 3 après le volume i386"""
    def __init__(self, f):
        self.f = f
        self.p3, self.p3fin = part3(f)
        self.v386 = Vue(f, self.p3 * SECT)

    def allouer(self, data):
        vol = both32(80, self.v386.lire(16))
        nb = max(1, (len(data) + BLK - 1) // BLK)
        if (self.p3 * SECT + (vol + nb) * BLK) > (self.p3fin + 1) * SECT:
            sys.exit("plus de place : isoedit.py ISO agrandir MIO")
        self.v386.ecrire(vol * BLK, data.ljust(nb * BLK, b"\0"))
        self.v386.ecrire(16 * BLK + 80, b32(vol + nb))
        return vol                                   # bloc relatif à la partition 3

    def ext_pour(self, edition, bloc_rel):
        return bloc_rel if edition == "i386" else self.p3 * SECT // BLK + bloc_rel


def px_mode(rec, mode):
    """remplace st_mode dans l'entrée PX (Rock Ridge) d'un enregistrement"""
    r = bytearray(rec)
    lid = r[32]
    i = 33 + lid + (1 if lid % 2 == 0 else 0)
    while i + 4 <= len(r):
        sig, ln = bytes(r[i:i + 2]), r[i + 2]
        if ln < 4:
            break
        if sig == b"PX":
            r[i + 4:i + 12] = b32(mode)
        i += ln
    return bytes(r)


def mode_de(rec):
    lid = rec[32]
    i = 33 + lid + (1 if lid % 2 == 0 else 0)
    while i + 4 <= len(rec):
        sig, ln = rec[i:i + 2], rec[i + 2]
        if ln < 4:
            break
        if sig == b"PX":
            return both32(4, rec[i:i + ln])
        i += ln
    return None


def nouvel_enreg(modele, nom, ext, taille, mode, dossier=False):
    nomb = nom.encode()
    iso = ("".join(c if c.isalnum() else "_" for c in nom.upper())[:28] + ";1").encode()
    lid = modele[32]
    su = modele[33 + lid + (1 if lid % 2 == 0 else 0):]
    nsu, i = b"", 0
    while i + 4 <= len(su):
        sig, ln = su[i:i + 2], su[i + 2]
        if ln < 4:
            break
        if sig == b"NM":
            nsu += b"NM" + bytes([5 + len(nomb), 1, 0]) + nomb
        elif sig in (b"CE", b"SL"):
            pass                                     # pas de continuation ni de lien dans le nouvel enregistrement
        else:
            nsu += su[i:i + ln]
        i += ln
    if b"NM" not in nsu:
        nsu += b"NM" + bytes([5 + len(nomb), 1, 0]) + nomb
    r = bytearray(modele[:33]) + iso
    if len(iso) % 2 == 0:
        r += b"\0"
    r += nsu
    if len(r) % 2:
        r += b"\0"
    assert len(r) < 256
    r[0], r[1] = len(r), 0
    r[2:10] = b32(ext); r[10:18] = b32(taille)
    r[25] = 2 if dossier else 0
    r[32] = len(iso)
    return px_mode(bytes(r), mode)


def enreg_point(modele, ident, ext, taille):
    """enregistrement « . » (ident 0) ou « .. » (ident 1) : modèle sans NM/CE/SL"""
    lid = modele[32]
    su = modele[33 + lid + (1 if lid % 2 == 0 else 0):]
    nsu, i = b"", 0
    while i + 4 <= len(su):
        sig, ln = su[i:i + 2], su[i + 2]
        if ln < 4:
            break
        if sig not in (b"NM", b"CE", b"SL", b"SP", b"ER", b"RR"):
            nsu += su[i:i + ln]
        i += ln
    r = bytearray(modele[:33]) + bytes([ident]) + nsu
    if len(r) % 2:
        r += b"\0"
    r[0] = len(r); r[1] = 0
    r[2:10] = b32(ext); r[10:18] = b32(taille)
    r[25] = 2; r[32] = 1
    return px_mode(bytes(r), 0o040755)


def inserer(v, z, edition, dossier, rec):
    """ajoute l'enregistrement rec dans le répertoire « dossier » (recopie du répertoire s'il est plein)"""
    rd, pp = trouver(v, dossier)
    assert rd is not None, f"répertoire absent : {dossier}"
    dpos, drec, dext, dtaille = rd
    data = bytearray(v.lire(dext, (dtaille + BLK - 1) // BLK)[:dtaille])
    dernier = (len(data) - 1) // BLK * BLK
    fin_util = dernier
    for i, r in entrees(bytes(data[dernier:])):
        fin_util = dernier + i + r[0]
    if fin_util + len(rec) <= dernier + BLK:
        v.ecrire(dext * BLK + fin_util, rec)
        return False
    ndata = bytes(data) + rec + b"\0" * (BLK - len(rec))
    nb_bloc = z.allouer(ndata)
    next_ = z.ext_pour(edition, nb_bloc)
    ntaille = len(ndata)
    v.ecrire(dpos + 2, b32(next_) + b32(ntaille))
    v.ecrire(next_ * BLK + 2, b32(next_) + b32(ntaille))
    for i, r in entrees(ndata):
        if (r[25] & 2) and not (r[32] == 1 and r[33] in (0, 1)):
            sext = both32(2, r)
            s0 = v.lire(sext)
            l0 = s0[0]
            assert s0[l0 + 32] == 1 and s0[l0 + 33] == 1, "« .. » attendu"
            v.ecrire(sext * BLK + l0 + 2, b32(next_) + b32(ntaille))
    return True


def creer_dossier(v, z, edition, chemin):
    """crée le répertoire « chemin » (et ses parents absents)"""
    if trouver(v, chemin)[0] is not None:
        return
    parent, nom = chemin.rstrip("/").rsplit("/", 1)
    parent = parent or "/"
    if parent != "/":
        creer_dossier(v, z, edition, parent)
    rp, _ = trouver(v, parent) if parent != "/" else (None, None)
    if parent == "/":
        pext, ptaille = racine(v)
        modele = v.lire(pext)[:v.lire(pext)[0]]
    else:
        _, prec, pext, ptaille = rp
        modele = prec
    blk = z.allouer(b"\0" * BLK)
    ext = z.ext_pour(edition, blk)
    d = enreg_point(modele, 0, ext, BLK) + enreg_point(modele, 1, pext, ptaille)
    v.ecrire(ext * BLK, d)
    rec = nouvel_enreg(modele, nom, ext, BLK, 0o040755, dossier=True)
    inserer(v, z, edition, parent, rec)
    # le parent a pu être recopié : « .. » du nouveau répertoire doit suivre
    rp2, _ = trouver(v, parent) if parent != "/" else (None, None)
    if parent != "/":
        _, _, pext2, ptaille2 = rp2
        l0 = v.lire(ext)[0]
        v.ecrire(ext * BLK + l0 + 2, b32(pext2) + b32(ptaille2))
    print(f"[pou] {edition} {chemin}/ : répertoire créé")


def poser(iso, edition, chemin, local, mode=None):
    contenu = open(local, "rb").read()
    with open(iso, "r+b") as f:
        z = Zone(f)
        v = z.v386 if edition == "i386" else Vue(f, 0)
        res, parent = trouver(v, chemin)
        if res is not None:
            pos, rec, ext, taille = res
            if v.lire(ext, (taille + BLK - 1) // BLK)[:taille] == contenu and (mode is None or mode_de(rec) == (0o100000 | mode)):
                print(f"[pou] {edition} {chemin} : identique"); return
            bloc = z.allouer(contenu)
            e = z.ext_pour(edition, bloc)
            v.ecrire(pos + 2, b32(e) + b32(len(contenu)))
            if mode is not None:
                v.f.seek(v.off + pos); r = v.f.read(rec[0])
                v.ecrire(pos, px_mode(r, 0o100000 | mode))
            print(f"[pou] {edition} {chemin} : remplacé ({taille} -> {len(contenu)} o)")
        else:
            dossier, nom = chemin.rsplit("/", 1)
            if trouver(v, dossier)[0] is None:
                creer_dossier(v, z, edition, dossier)
            rd, pp = trouver(v, dossier)
            assert rd is not None, f"répertoire absent : {dossier}"
            dpos, drec, dext, dtaille = rd
            data = bytearray(v.lire(dext, (dtaille + BLK - 1) // BLK)[:dtaille])
            modele = None
            for i, r in entrees(bytes(data)):
                if r[32] == 1 and r[33] in (0, 1):
                    continue
                if not (r[25] & 2) and mode_de(r) is not None:
                    modele = r; break
            if modele is None:                        # répertoire sans fichier : modèle = n'importe quel fichier de l'édition
                modele = trouver(v, "/boot/loader.conf")[0][1]
            m = mode if mode is not None else 0o644
            bloc = z.allouer(contenu)
            rec = nouvel_enreg(modele, nom, z.ext_pour(edition, bloc), len(contenu), 0o100000 | m)
            # place dans le dernier bloc du répertoire ?
            dernier = (len(data) - 1) // BLK * BLK
            fin_util = dernier
            for i, r in entrees(bytes(data[dernier:])):
                fin_util = dernier + i + r[0]
            if fin_util + len(rec) <= dernier + BLK:
                v.ecrire(dext * BLK + fin_util, rec)
                print(f"[pou] {edition} {chemin} : ajouté ({len(contenu)} o)")
            else:
                # recopie du répertoire avec un bloc de plus
                ndata = bytes(data) + rec + b"\0" * (BLK - len(rec))
                nb_bloc = z.allouer(ndata)
                next_ = z.ext_pour(edition, nb_bloc)
                ntaille = len(ndata)
                v.ecrire(dpos + 2, b32(next_) + b32(ntaille))          # enregistrement dans le parent
                v.ecrire(next_ * BLK + 2, b32(next_) + b32(ntaille))   # « . »
                for i, r in entrees(ndata):                            # « .. » des sous-répertoires
                    if (r[25] & 2) and not (r[32] == 1 and r[33] in (0, 1)):
                        sext = both32(2, r)
                        s0 = v.lire(sext)
                        l0 = s0[0]
                        assert s0[l0 + 32] == 1 and s0[l0 + 33] == 1, "« .. » attendu"
                        v.ecrire(sext * BLK + l0 + 2, b32(next_) + b32(ntaille))
                print(f"[pou] {edition} {chemin} : ajouté ({len(contenu)} o), répertoire {dossier} recopié ({dtaille} -> {ntaille} o)")
        f.flush()
        res, _ = trouver(v, chemin)
        assert res is not None
        pos, rec, ext, taille = res
        assert v.lire(ext, (taille + BLK - 1) // BLK)[:taille] == contenu, "relecture différente"


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) >= 3 and a[1] == "agrandir":
        agrandir(a[0], int(a[2]))
    elif len(a) >= 2 and a[1] == "annuler":
        annuler(a[0])
    elif len(a) >= 5 and a[1] == "poser":
        poser(a[0], a[2], a[3], a[4], int(a[5], 8) if len(a) > 5 else None)
    else:
        print(__doc__); sys.exit(2)
