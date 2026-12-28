#!/usr/bin/env python3
"""Reproduit, hors de FreeBSD, les effets d'installation de pkg(8) utiles
à une image Live :
  - utilisateurs et groupes déclarés par les paquets (identifiants officiels
    des fichiers UIDs/GIDs de l'arbre des ports) ;
  - copie des fichiers « sample » vers leur nom définitif (@sample) ;
  - ajout des shells installés dans /etc/shells (@shell).

Usage : postinstall.py RACINE dossier_manifestes UIDs GIDs
"""
import glob, json, os, shutil, sys

root, mandir, uids_f, gids_f = sys.argv[1:5]
manifests = [json.load(open(m)) for m in sorted(glob.glob(os.path.join(mandir, "*.json")))]

users, groups = set(), set()
for d in manifests:
    users |= set(d.get("users", []))
    groups |= set(d.get("groups", []))

def table(path):
    t = {}
    for line in open(path):
        if line.strip() and not line.startswith("#"):
            t[line.split(":")[0]] = line.rstrip("\n")
    return t

UIDS, GIDS = table(uids_f), table(gids_f)

def existing(path):
    return {l.split(":")[0] for l in open(path) if l.strip() and not l.startswith("#")}

etc = os.path.join(root, "etc")
have_g = existing(os.path.join(etc, "group"))
with open(os.path.join(etc, "group"), "a") as g:
    for name in sorted(groups - have_g):
        if name in GIDS:
            g.write(GIDS[name] + "\n")
        else:
            print(f"[pou] groupe inconnu ignoré : {name}")

have_u = existing(os.path.join(etc, "master.passwd"))
with open(os.path.join(etc, "master.passwd"), "a") as mp, \
     open(os.path.join(etc, "passwd"), "a") as pw:
    for name in sorted(users - have_u):
        if name not in UIDS:
            print(f"[pou] utilisateur inconnu ignoré : {name}")
            continue
        f = UIDS[name].split(":")
        # UIDs : nom:*:uid:gid:classe:change:expire:gecos:home:shell
        mp.write(":".join(f) + "\n")
        pw.write(":".join([f[0], "*", f[2], f[3], f[7], f[8], f[9]]) + "\n")
        home = f[8]
        if home not in ("/nonexistent", "/var/empty"):
            hp = os.path.join(root, home.lstrip("/"))
            os.makedirs(hp, exist_ok=True)
            os.chown(hp, int(f[2]), int(f[3]))

# @sample : scripts lua « -- args: source destination »
samples = 0
for d in manifests:
    prefix = d.get("prefix", "/usr/local")
    for script in d.get("lua_scripts", {}).get("post-install", []):
        first = script.strip().splitlines()[0] if script.strip() else ""
        if not first.startswith("-- args:"):
            continue
        args = first[len("-- args:"):].split()
        for src, dst in zip(args[0::2], args[1::2]):
            s = os.path.join(root, prefix.lstrip("/"), src) if not src.startswith("/") else os.path.join(root, src.lstrip("/"))
            t = os.path.join(root, prefix.lstrip("/"), dst) if not dst.startswith("/") else os.path.join(root, dst.lstrip("/"))
            if os.path.exists(s) and not os.path.exists(t):
                shutil.copy2(s, t)
                samples += 1
# Filet de sécurité : *.sample restants dans /usr/local/etc
for s in glob.glob(os.path.join(root, "usr/local/etc/**/*.sample"), recursive=True):
    t = s[: -len(".sample")]
    if not os.path.exists(t):
        shutil.copy2(s, t)
        samples += 1

# @shell
shells = os.path.join(etc, "shells")
known = set(open(shells).read().split())
with open(shells, "a") as sh:
    for d in manifests:
        for f in d.get("files", {}):
            if f in ("/usr/local/bin/bash", "/usr/local/bin/zsh", "/usr/local/bin/fish") and f not in known:
                sh.write(f + "\n")
                known.add(f)

print(f"[pou] {len(groups)} groupes, {len(users)} utilisateurs système, {samples} fichiers sample")
