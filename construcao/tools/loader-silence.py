#!/usr/bin/env python3
"""Rend loader.efi muet : aucun texte, aucune marque FreeBSD avant le noyau.

usage : loader-silence.py DOSSIER_BOOT

  - boot/loader-texte.efi : copie intacte (modes « texte » et « vidéo sans échec »)
  - boot/loader.efi       : même programme dont les messages d'information sont
                            vidés (le premier octet de chaque chaîne devient 0).

Les chaînes sont des formats de printf() uniquement affichés pour information
(bannière « FreeBSD/amd64 EFI loader », liste BootOrder, framebuffer…).
Aucune chaîne n'est modifiée si elle n'apparaît pas telle quelle, précédée d'un
octet nul : le script est donc sûr à rejouer et à relancer sur une autre version.
"""
import os, shutil, sys

CHAINES = [
    b"FreeBSD/amd64 EFI loader, Revision 3.0\n",
    b"Consoles: ",
    b"    Reading loader env vars from %s\n",
    b"Setting currdev to %s\n",
    b"    Setting currdev to configured rootdev %s\n",
    b"    Setting currdev to UEFI path %s\n",
    b"   Command line arguments:",
    b"   Image base: 0x%lx\n",
    b"   EFI version: %d.%02d\n",
    b"   EFI Firmware: %S (rev %d.%02d)\n",
    b"   Console: %s (%#x)\n",
    b"   Load Path: %S\n",
    b"   Load Device: %S\n",
    b"   BootCurrent: %04x\n",
    b"   BootOrder:",
    b" %04x%s",
    b"   BootInfo Path: %S\n",
    b"Ignoring Boot%04x: Device Path not found\n",
    b"Ignoring Boot%04x: No Media Path\n",
    b"Ignoring Boot%04x: Only one DP found\n",
    b"Ignoring Boot%04x: sanity check failed\n",
    b"    Ignoring UEFI boot manager\n",
    b"Trying ESP: %S\n",
    b"---------- Entry %d ----------\n",
    b"Loading splash ok\n",
    b"Loading shutdown splash ok\n",
    b"can't find '%s'",
    b"EFI framebuffer information:\n",
    b"addr, size     0x%jx, 0x%jx\n",
    b"dimensions     %d x %d\n",
    b"stride         %d\n",
    b"masks          0x%08x, 0x%08x, 0x%08x, 0x%08x\n",
    b"staging %#jx\n",
    b"staging slop %#lx\n",
    b"%scopying staging tramp %p PT4 %p\n",
    b"Start @ 0x%lx ...\n",
    b"Booting [%s] in %d second%s... ",
    b"Hit [Enter] to boot immediately, or any other key for command prompt.",
]


def main(boot):
    src = os.path.join(boot, "loader.efi")
    texte = os.path.join(boot, "loader-texte.efi")
    if not os.path.exists(texte):
        shutil.copyfile(src, texte)          # première fois : l'original devient la version « texte »
    d = bytearray(open(texte, "rb").read())
    n = 0
    for s in CHAINES:
        ancre = b"\0" + s + b"\0"
        i = d.find(ancre)
        if i < 0 or d.find(ancre, i + 1) >= 0:
            continue                          # absente ou ambiguë : on n'y touche pas
        d[i + 1] = 0
        n += 1
    tmp = src + ".silence"
    with open(tmp, "wb") as f:
        f.write(d)
    os.chmod(tmp, 0o555)
    os.replace(tmp, src)                      # remplace aussi le lien dur éventuel
    os.chmod(texte, 0o555)
    print(f"[pou] loader.efi muet : {n}/{len(CHAINES)} chaînes vidées")


if __name__ == "__main__":
    main(sys.argv[1])
