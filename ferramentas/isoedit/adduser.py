#!/usr/bin/env python3
"""Ajoute un utilisateur à une racine FreeBSD sans pw(8) (hôte Linux).
pwd.db est reconstruit au démarrage par rc.d/pou_dbs.

Usage : adduser.py RACINE login uid "Nom complet" classe groupe1,groupe2
Mot de passe vide : connexion sans mot de passe (système Live).
"""
import os, sys

root, login, uid, gecos, cls, extra = sys.argv[1:7]
etc = os.path.join(root, "etc")
home = f"/home/{login}"

with open(os.path.join(etc, "master.passwd"), "a") as f:
    f.write(f"{login}::{uid}:{uid}:{cls}:0:0:{gecos}:{home}:/bin/sh\n")
with open(os.path.join(etc, "passwd"), "a") as f:
    f.write(f"{login}:*:{uid}:{uid}:{gecos}:{home}:/bin/sh\n")

lines = open(os.path.join(etc, "group")).read().splitlines()
wanted = set(extra.split(","))
out = []
for l in lines:
    parts = l.split(":")
    if len(parts) == 4 and parts[0] in wanted:
        members = [m for m in parts[3].split(",") if m]
        if login not in members:
            members.append(login)
        parts[3] = ",".join(members)
        l = ":".join(parts)
    out.append(l)
out.append(f"{login}:*:{uid}:")
open(os.path.join(etc, "group"), "w").write("\n".join(out) + "\n")

os.makedirs(os.path.join(root, home.lstrip("/")), exist_ok=True)
print(f"[pou] utilisateur {login} ({uid}) ajouté")
