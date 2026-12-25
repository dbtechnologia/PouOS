#!/usr/bin/env python3
"""Construit les paquets de pilotes pouOS (.bundle / .kext, style macOS).

Usage : kexts.py RACINE catalogue.txt

  /System/Library/Extensions/<Famille>.bundle/
      Contents/Info.plist
      Contents/PlugIns/<Fabricant>/<Génération>/<Nom>.kext/
          Contents/Info.plist          identifiant, version, modules, correspondance PCI
          Contents/FreeBSD/<module>.ko -> lien vers /boot/kernel ou /boot/modules
          Contents/Resources/

Les modules restent à leur place habituelle (le noyau les y cherche) : le
paquet .kext les décrit, les regroupe et permet de les gérer (pou-kext).
"""
import os, plistlib, re, sys

RACINE, CATALOGUE = sys.argv[1], sys.argv[2]
EXT = os.path.join(RACINE, "System/Library/Extensions")


def propre(s):
    s = re.split(r"\s*\(", s)[0]
    return re.sub(r"[^A-Za-z0-9.+-]+", "-", s).strip("-") or "Generique"


def trouver(mod):
    for d in ("boot/kernel", "boot/modules"):
        if os.path.exists(os.path.join(RACINE, d, mod + ".ko")):
            return "/" + d + "/" + mod + ".ko"
    return None


familles = {}
n = 0
for ligne in open(CATALOGUE, encoding="utf-8"):
    if not ligne.strip() or ligne.startswith("#"):
        continue
    fam, fab, gen, nom, mods, pci, desc = ligne.rstrip("\n").split("|")
    mods = mods.split(",")
    chemins = {m: trouver(m) for m in mods}
    absents = [m for m, c in chemins.items() if c is None]
    if len(absents) == len(mods):
        print(f"  (ignoré, modules absents) {nom}")
        continue
    kext = os.path.join(EXT, fam + ".bundle", "Contents", "PlugIns", propre(fab), propre(gen), nom + ".kext", "Contents")
    os.makedirs(os.path.join(kext, "FreeBSD"), exist_ok=True)
    os.makedirs(os.path.join(kext, "Resources"), exist_ok=True)
    for m, c in chemins.items():
        if c:
            lien = os.path.join(kext, "FreeBSD", m + ".ko")
            if os.path.lexists(lien):
                os.remove(lien)
            os.symlink(c, lien)
    correspondance = []
    for p in pci.split(","):
        if p in ("-", ""):
            continue
        if p == "usb":
            correspondance.append({"IOProviderClass": "IOUSBDevice"})
            continue
        v, _, c = p.partition(":")
        d = {"IOProviderClass": "IOPCIDevice"}
        if v != "-": d["IOPCIVendor"] = "0x" + v
        if c not in ("-", ""): d["IOPCIClass"] = "0x" + c
        correspondance.append(d)
    info = {
        "CFBundleIdentifier": f"org.pouos.driver.{propre(fab).lower()}.{nom.lower()}",
        "CFBundleName": nom,
        "CFBundlePackageType": "KEXT",
        "CFBundleShortVersionString": "1.0",
        "CFBundleGetInfoString": desc,
        "POUFamily": fam,
        "POUVendor": fab,
        "POUGeneration": gen,
        "POUModules": [m for m in mods if chemins[m]],
        "IOKitPersonalities": correspondance,
        "OSBundleRequired": "Root" if fam == "IOStorageFamily" else "Safe Boot" if fam == "IOHIDFamily" else "",
    }
    with open(os.path.join(kext, "Info.plist"), "wb") as f:
        plistlib.dump(info, f)
    familles.setdefault(fam, 0)
    familles[fam] += 1
    n += 1

for fam, nb in familles.items():
    with open(os.path.join(EXT, fam + ".bundle", "Contents", "Info.plist"), "wb") as f:
        plistlib.dump({"CFBundleIdentifier": f"org.pouos.{fam.lower()}", "CFBundleName": fam,
                       "CFBundlePackageType": "BNDL", "CFBundleShortVersionString": "1.0",
                       "POUPlugInCount": nb}, f)
os.makedirs(os.path.join(RACINE, "Library/Extensions"), exist_ok=True)
print(f"{n} pilotes .kext dans {len(familles)} familles .bundle")
