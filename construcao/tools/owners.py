#!/usr/bin/env python3
"""Rétablit les propriétaires des fichiers de paquets extraits sur Linux.

Les archives pkg de FreeBSD stockent le propriétaire par son nom
(root:wheel, root:cups…) et un identifiant numérique fictif (65534).
On attribue les identifiants FreeBSD réels à partir des noms, puis on
restaure le mode : sous Linux, chown() efface les bits setuid/setgid.

Usage : owners.py RACINE UIDs GIDs archive1 [archive2 ...]
(archives : base.txz, kernel.txz, lib32.txz et les .pkg)
"""
import os, stat, subprocess, sys

root, uids_f, gids_f = sys.argv[1:4]
archives = sys.argv[4:]

def table(path, col):
    t = {}
    for line in open(path):
        if line.strip() and not line.startswith("#"):
            f = line.rstrip("\n").split(":")
            t[f[0]] = int(f[col])
    return t

users = table(os.path.join(root, "etc/master.passwd"), 2)
users.update({k: v for k, v in table(uids_f, 2).items() if k not in users})
groups = table(os.path.join(root, "etc/group"), 2)
groups.update({k: v for k, v in table(gids_f, 2).items() if k not in groups})

def set_owner(path, uid, gid):
    st = os.lstat(path)
    if (st.st_uid, st.st_gid) == (uid, gid):
        return
    os.lchown(path, uid, gid)
    if not stat.S_ISLNK(st.st_mode):
        os.chmod(path, stat.S_IMODE(st.st_mode))   # setuid/setgid rétablis

# 1. Cas général : tout ce qui porte l'identifiant fictif devient root:wheel
fixed = 0
for dirpath, dirnames, filenames in os.walk(root):
    for n in dirnames + filenames:
        p = os.path.join(dirpath, n)
        st = os.lstat(p)
        if st.st_uid == 65534 or st.st_gid == 65534:
            uid = 0 if st.st_uid == 65534 else st.st_uid
            gid = 0 if st.st_gid == 65534 else st.st_gid
            set_owner(p, uid, gid)
            fixed += 1

# 2. Exceptions déclarées dans les archives (root:cups, polkitd:wheel…)
special = 0
for archive in archives:
    out = subprocess.run(["bsdtar", "-tvf", archive],
                         capture_output=True, text=True).stdout
    for line in out.splitlines():
        f = line.split(None, 8)
        if len(f) < 9 or f[8].startswith("+"):
            continue
        uname, gname, path = f[2], f[3], f[8].rstrip("/")
        if " -> " in path:
            path = path.split(" -> ")[0]
        if " link to " in path:
            path = path.split(" link to ")[0]
        if (uname, gname) == ("root", "wheel"):
            continue
        p = os.path.join(root, path.lstrip("/"))
        if os.path.lexists(p):
            set_owner(p, users.get(uname, 0), groups.get(gname, 0))
            special += 1

print(f"[pou] propriétaires : {fixed} fichiers root:wheel, {special} cas particuliers")
