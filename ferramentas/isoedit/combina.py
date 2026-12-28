#!/usr/bin/env python3
"""Fabrique l'ISO UNIVERSELLE pouOS (64 bits + 32 bits) sur place.

Entrée  : l'ISO amd64 déjà rendue hybride (hybrid.py) et l'ISO i386 (édition Légère).
Sortie  : l'ISO amd64 modifiée SUR PLACE, suivie de l'ISO i386 comme troisième partition GPT.

Opérations (aucune réécriture de l'ISO amd64 : sur disque il faut à peine plus de place que l'image finale) :
  1. /boot/lua/local.lua de l'ISO amd64 est remplacé : le nouveau contenu est écrit dans le bourrage final de l'ISO (zone vide
     comptée dans la taille du volume) et l'enregistrement de répertoire est repointé. Même procédé qu'un « -map » de xorriso,
     sans recopier 12 Gio ; xorriso n'est jamais utilisé en ajout de session (le chargeur ne lit pas au-delà de 4 Gio).
  2. l'ancienne GPT de secours (fin d'image) est effacée ;
  3. l'ISO i386 est ajoutée, alignée sur 1 Mio, après avoir effacé sa zone système (MBR/GPT/isoboot : inutiles dans une
     partition, et une GPT imbriquée ferait apparaître des partitions fantômes) et son bourrage final ;
  4. la table GPT (primaire + secours) est réécrite avec les entrées existantes + « pouos-legere » (type FreeBSD UFS),
     le MBR protecteur est ajusté à la nouvelle taille.
L'ISO i386 est consommée (tronquée par la fin) au fur et à mesure pour ne pas doubler l'espace disque.

Usage : combina.py amd64.iso i386.iso local.lua [--garder]   (--garder : ne pas tronquer l'ISO i386, tests sur petits fichiers)
"""
import os, struct, sys, uuid, zlib

SECT, BLK = 512, 2048
MIB = 1 << 20
N_ENT, ENT_SZ = 128, 128
ENT_SECTS = N_ENT * ENT_SZ // SECT           # 32
FREEBSD_UFS = uuid.UUID("516e7cb6-6ecf-11d6-8ff8-00022d09712b")
CHUNK = 64 * MIB


def both32(le_at, buf):
    le = struct.unpack_from("<I", buf, le_at)[0]
    be = struct.unpack_from(">I", buf, le_at + 4)[0]
    if le != be:
        sys.exit("enregistrement ISO9660 incohérent")
    return le


def lire_bloc(f, n, nb=1):
    f.seek(n * BLK)
    return f.read(nb * BLK)


def chercher(f, chemin):
    """(octet de l'enregistrement de répertoire, extent, taille) du fichier `chemin` (sensible à la casse, Rock Ridge ignoré :
    xorriso -R écrit aussi le nom ISO ; on lit le nom Rock Ridge NM quand il existe)."""
    pvd = lire_bloc(f, 16)
    if pvd[0] != 1 or pvd[1:6] != b"CD001":
        sys.exit("pas de descripteur de volume primaire")
    racine = pvd[156:190]
    ext, taille = both32(2, racine), both32(10, racine)
    pos_dir = None
    for nom in [p for p in chemin.split("/") if p]:
        data = lire_bloc(f, ext, (taille + BLK - 1) // BLK)[:taille]
        # le System Use peut renvoyer vers une zone de continuation (CE) : on charge ces blocs au besoin
        trouve = None
        i = 0
        while i < len(data):
            ln = data[i]
            if ln == 0:
                i = (i // BLK + 1) * BLK
                continue
            rec = data[i:i + ln]
            lid = rec[32]
            ident = rec[33:33 + lid]
            # remplissage : si la longueur de l'identifiant est paire, un octet de bourrage suit
            deb = 33 + lid + (1 if lid % 2 == 0 else 0)
            su = rec[deb:]
            nm = rm_nom(f, su)
            n_ok = (nm if nm is not None else ident.split(b";")[0]).decode("utf-8", "replace")
            if n_ok == nom:
                trouve = (i, rec)
                break
            i += ln
        if trouve is None:
            sys.exit(f"{nom} introuvable dans {chemin}")
        i, rec = trouve
        pos_dir = ext * BLK + i
        ext, taille = both32(2, rec), both32(10, rec)
    return pos_dir, ext, taille


def rm_nom(f, su):
    """Nom Rock Ridge (NM) d'une zone System Use, en suivant les continuations CE."""
    nom = b""
    vu = False
    while su:
        i = 0
        ce = None
        while i + 4 <= len(su):
            sig, ln = su[i:i + 2], su[i + 2]
            if ln < 4:
                break
            if sig == b"NM":
                flags = su[i + 4]
                nom += su[i + 5:i + ln]
                vu = True
                if flags & 1:        # suite dans un autre NM
                    pass
            elif sig == b"CE":
                ce = (both32(4, su[i:i + ln]), both32(12, su[i:i + ln]), both32(20, su[i:i + ln]))
            elif sig == b"ST":
                break
            i += ln
        if ce is None:
            break
        blk, off, ln = ce
        su = lire_bloc(f, blk)[off:off + ln]
    return nom if vu else None


def crc_header(h):
    h = bytearray(h)
    struct.pack_into("<I", h, 16, 0)
    struct.pack_into("<I", h, 16, zlib.crc32(bytes(h[:92])) & 0xFFFFFFFF)
    return bytes(h)


def main(amd, i386, lua, garder=False):
    taille_amd = os.path.getsize(amd)
    if taille_amd % SECT:
        sys.exit("taille ISO amd64 non multiple de 512")
    taille_386 = os.path.getsize(i386)
    nouv = open(lua, "rb").read()

    with open(amd, "r+b") as f:
        # --- GPT existante (entrées 1 et 2 : isoboot, EFI) ---
        f.seek(SECT)
        h = f.read(SECT)
        if h[:8] != b"EFI PART":
            sys.exit("l'ISO amd64 n'est pas hybride (lancer hybrid.py d'abord)")
        (cur, bak, prem_us, dern_us) = struct.unpack_from("<QQQQ", h, 24)
        disk_guid = h[56:72]
        f.seek(2 * SECT)
        ents = bytearray(f.read(N_ENT * ENT_SZ))
        n_exist = sum(1 for k in range(N_ENT) if ents[k * ENT_SZ:k * ENT_SZ + 16] != b"\0" * 16)
        if n_exist != 2:
            sys.exit(f"{n_exist} partitions GPT attendues : 2 (déjà combinée ?)")

        # --- volume ISO9660 : nombre de blocs ---
        pvd = lire_bloc(f, 16)
        vol_blocs = both32(80, pvd)
        fin_vol = vol_blocs * BLK
        if fin_vol > taille_amd:
            sys.exit("volume plus grand que le fichier")

        # --- 1. local.lua : écrit juste après la fin du volume (dans le bourrage de xorriso), volume agrandi d'autant ---
        pos_rec, ext_old, taille_old = chercher(f, "/boot/lua/local.lua")
        reserve = (ENT_SECTS + 1) * SECT                      # GPT de secours actuelle
        nb = (len(nouv) + BLK - 1) // BLK
        zone_deb = fin_vol
        zone_fin = zone_deb + nb * BLK
        if zone_fin > taille_amd - reserve:
            sys.exit("pas assez de bourrage après le volume pour local.lua")
        f.seek(zone_deb)
        if f.read(zone_fin - zone_deb).strip(b"\0"):
            sys.exit("bourrage final non vide : pas de place pour local.lua")
        f.seek(zone_deb)
        f.write(nouv.ljust(nb * BLK, b"\0"))
        nouvel_ext = zone_deb // BLK
        # enregistrement du fichier : extent à l'octet 2/6, taille à 10/14
        f.seek(pos_rec + 2)
        f.write(struct.pack("<I", nouvel_ext) + struct.pack(">I", nouvel_ext)
                + struct.pack("<I", len(nouv)) + struct.pack(">I", len(nouv)))
        # descripteur de volume primaire : taille du volume (octets 80 et 84)
        nv = vol_blocs + nb
        f.seek(16 * BLK + 80)
        f.write(struct.pack("<I", nv) + struct.pack(">I", nv))
        print(f"[pou] local.lua : extent {ext_old} ({taille_old} o) -> {nouvel_ext} ({len(nouv)} o) ; volume {vol_blocs} -> {nv} blocs")

        # --- 2. effacement de l'ancienne GPT de secours ---
        f.seek(taille_amd - reserve)
        f.write(b"\0" * reserve)

        # --- 3. partition i386 ---
        debut = ((taille_amd + MIB - 1) // MIB) * MIB
        f.truncate(debut)                                      # (re)crée le trou d'alignement
        fin_386 = debut + ((taille_386 + MIB - 1) // MIB) * MIB
        f.truncate(fin_386)
        src = open(i386, "r+b")
        restant = taille_386
        while restant > 0:
            n = min(CHUNK, restant)
            restant -= n
            src.seek(restant)
            data = bytearray(src.read(n))
            # zones à effacer dans la copie : système (32 Kio) et bourrage final (GPT de secours de l'ISO i386)
            if restant == 0:
                data[0:32768] = b"\0" * 32768
            fin_data = restant + n
            if fin_data == taille_386:
                k = min(len(data), (ENT_SECTS + 1) * SECT)
                data[len(data) - k:] = b"\0" * k
            f.seek(debut + restant)
            f.write(data)
            if not garder:
                src.truncate(restant)
        src.close()
        taille_part = ((taille_386 + MIB - 1) // MIB) * MIB

        # --- 4. GPT : entrées + en-têtes ---
        total = (fin_386 // SECT) + ENT_SECTS + 1
        f.truncate(total * SECT)
        e3 = (FREEBSD_UFS.bytes_le + uuid.uuid4().bytes_le
              + struct.pack("<QQQ", debut // SECT, (debut + taille_part) // SECT - 1, 0)
              + "pouos-legere".encode("utf-16-le").ljust(72, b"\0"))
        ents[2 * ENT_SZ:3 * ENT_SZ] = e3
        crc_ents = zlib.crc32(bytes(ents)) & 0xFFFFFFFF
        backup_lba = total - 1
        dern_us = total - 2 - ENT_SECTS

        def hdr(cur_lba, other, ent_lba):
            b = bytearray(struct.pack("<8sIIIIQQQQ16sQIII", b"EFI PART", 0x00010000, 92, 0, 0,
                                      cur_lba, other, prem_us, dern_us, disk_guid, ent_lba,
                                      N_ENT, ENT_SZ, crc_ents))
            return crc_header(bytes(b)).ljust(SECT, b"\0")

        f.seek(SECT)
        f.write(hdr(1, backup_lba, 2))
        f.seek(2 * SECT)
        f.write(bytes(ents))
        f.seek((total - 1 - ENT_SECTS) * SECT)
        f.write(bytes(ents))
        f.write(hdr(backup_lba, 1, total - 1 - ENT_SECTS))
        # MBR protecteur : nombre de secteurs
        f.seek(446 + 12)
        f.write(struct.pack("<I", min(total - 1, 0xFFFFFFFF)))
    print(f"[pou] ISO universelle : amd64 {taille_amd // MIB} Mio + i386 partition 3 LBA {debut // SECT}-"
          f"{(debut + taille_part) // SECT - 1}, {total} secteurs ({total * SECT / 2**30:.2f} Gio)")


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    if len(a) != 3:
        sys.exit(__doc__)
    main(*a, garder="--garder" in sys.argv)
