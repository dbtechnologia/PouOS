#!/usr/bin/env python3
"""Rend une ISO pouOS démarrable sur clé USB / carte SD (BIOS et UEFI).

Écrit dans la zone système de l'ISO (32 premiers Kio) :
  - un MBR protecteur avec le code pmbr de FreeBSD ;
  - une table GPT avec deux partitions :
      1. freebsd-boot : isoboot (démarrage BIOS depuis la clé)
      2. EFI          : pointe sur l'image FAT déjà présente dans l'ISO
et la copie de secours de la GPT dans le bourrage final de l'ISO.
Même principe que mkisoimages.sh de FreeBSD (mkimg + dd).

Usage : hybrid.py image.iso pmbr isoboot
"""
import os, re, struct, subprocess, sys, uuid, zlib

SECT = 512
FREEBSD_BOOT = uuid.UUID("83bd6b9d-7f41-11dc-be0b-001560b84f0f")
EFI_SYS = uuid.UUID("c12a7328-f81f-11d2-ba4b-00a0c93ec93b")
N_ENT, ENT_SZ = 128, 128
ENT_SECTS = N_ENT * ENT_SZ // SECT          # 32


def esp_extent(iso):
    """LBA (blocs de 2048) et taille de /boot/efiboot.img dans l'ISO."""
    out = subprocess.run(
        ["xorriso", "-indev", iso, "-find", "/boot/efiboot.img", "-exec", "report_lba"],
        capture_output=True, text=True).stdout
    # « File data lba:  0 ,   12345 ,      2048 ,    4194304 , '/boot/efiboot.img' »
    m = re.search(r"File data lba:\s*\d+\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", out)
    if not m:
        sys.exit("efiboot.img introuvable dans l'ISO")
    lba, blocks, size = map(int, m.groups())
    return lba, size


def entry(type_guid, first, last, name):
    return (type_guid.bytes_le + uuid.uuid4().bytes_le
            + struct.pack("<QQQ", first, last, 0)
            + name.encode("utf-16-le").ljust(72, b"\0"))


def header(cur, backup, first_usable, last_usable, disk_guid, ent_lba, ent_crc):
    h = bytearray(struct.pack(
        "<8sIIIIQQQQ16sQIII",
        b"EFI PART", 0x00010000, 92, 0, 0,
        cur, backup, first_usable, last_usable,
        disk_guid.bytes_le, ent_lba, N_ENT, ENT_SZ, ent_crc))
    struct.pack_into("<I", h, 16, zlib.crc32(h) & 0xFFFFFFFF)
    return bytes(h).ljust(SECT, b"\0")


def main(iso, pmbr_path, isoboot_path):
    total = os.path.getsize(iso) // SECT
    pmbr = open(pmbr_path, "rb").read()
    isoboot = open(isoboot_path, "rb").read()

    boot_first = 2 + ENT_SECTS                         # LBA 34
    boot_last = boot_first + (len(isoboot) + SECT - 1) // SECT - 1
    if (boot_last + 1) * SECT > 32768:
        sys.exit("isoboot trop grand pour la zone système")

    # POU_SANS_EFI=1 (édition i386, BIOS seulement) : pas d'image EFI, la GPT ne décrit que isoboot
    sans_efi = os.environ.get("POU_SANS_EFI") == "1"
    if sans_efi:
        esp_first = esp_last = 0
        ents = entry(FREEBSD_BOOT, boot_first, boot_last, "pouos-iso-boot").ljust(N_ENT * ENT_SZ, b"\0")
    else:
        esp_lba, esp_size = esp_extent(iso)
        esp_first = esp_lba * 4
        esp_last = esp_first + esp_size // SECT - 1
        ents = (entry(FREEBSD_BOOT, boot_first, boot_last, "pouos-iso-boot")
                + entry(EFI_SYS, esp_first, esp_last, "pouos-iso-efi")).ljust(N_ENT * ENT_SZ, b"\0")
    ent_crc = zlib.crc32(ents) & 0xFFFFFFFF
    disk_guid = uuid.uuid4()
    backup_lba = total - 1
    first_usable, last_usable = boot_first, total - 2 - ENT_SECTS

    # Le bourrage final de l'ISO doit être vide pour accueillir la GPT de secours
    with open(iso, "rb") as f:
        f.seek((total - 1 - ENT_SECTS) * SECT)
        if f.read((ENT_SECTS + 1) * SECT).strip(b"\0"):
            sys.exit("pas de bourrage libre en fin d'ISO (xorriso -padding)")

    mbr = bytearray(pmbr[:446].ljust(446, b"\0"))
    mbr += struct.pack("<B3sB3sII", 0, b"\x00\x02\x00", 0xEE, b"\xff\xff\xff",
                       1, min(total - 1, 0xFFFFFFFF))
    mbr += b"\0" * 48 + b"\x55\xaa"

    sysarea = bytearray(32768)
    sysarea[0:SECT] = mbr
    sysarea[SECT:2 * SECT] = header(1, backup_lba, first_usable, last_usable,
                                    disk_guid, 2, ent_crc)
    sysarea[2 * SECT:2 * SECT + len(ents)] = ents
    sysarea[boot_first * SECT:boot_first * SECT + len(isoboot)] = isoboot

    with open(iso, "r+b") as f:
        f.seek(0)
        f.write(sysarea)
        f.seek((total - 1 - ENT_SECTS) * SECT)
        f.write(ents)
        f.write(header(backup_lba, 1, first_usable, last_usable, disk_guid,
                       total - 1 - ENT_SECTS, ent_crc))
    print(f"[pou] GPT hybride : isoboot LBA {boot_first}-{boot_last}, "
          + ("sans EFI" if sans_efi else f"EFI LBA {esp_first}-{esp_last}") + f", {total} secteurs")


if __name__ == "__main__":
    main(*sys.argv[1:4])
