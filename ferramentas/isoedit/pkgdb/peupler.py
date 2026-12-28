#!/usr/bin/env python3
"""Peuple une base pkg (schéma créé par pkg lui-même, version 42) avec les manifestes des paquets déjà extraits dans l'ISO.
Usage : peupler.py modele.sqlite dossier_manifestes top.txt sortie.sqlite
Les paquets listés dans top.txt sont « installés à la main » (automatic=0), les autres sont des dépendances (automatic=1).
"""
import json, os, shutil, sqlite3, sys, time, glob

modele, dman, top, sortie = sys.argv[1:5]
shutil.copy(modele, sortie)
c = sqlite3.connect(sortie)
tops = {l.strip() for l in open(top) if l.strip()}
SCRIPTS = ["pre-install", "post-install", "pre-deinstall", "post-deinstall", "pre-upgrade", "post-upgrade", "install", "deinstall", "upgrade"]
LOGIC = {"single": 1, "or": ord("|"), "and": ord("&")}
now = int(time.time())


def ident(table, col, val, idcol="id"):
    r = c.execute("SELECT %s FROM %s WHERE %s=?" % (idcol, table, col), (val,)).fetchone()
    if r:
        return r[0]
    return c.execute("INSERT INTO %s (%s) VALUES (?)" % (table, col), (val,)).lastrowid


n = 0
for f in sorted(glob.glob(os.path.join(dman, "*.json"))):
    m = json.load(open(f))
    cur = c.execute("INSERT INTO packages (origin,name,version,comment,desc,mtree_id,message,arch,maintainer,www,prefix,flatsize,automatic,locked,licenselogic,time,manifestdigest,pkg_format_version,dep_formula,vital) VALUES (?,?,?,?,?,NULL,?,?,?,?,?,?,?,0,?,?,NULL,NULL,NULL,0)",
                    (m["origin"], m["name"], m["version"], m.get("comment", ""), m.get("desc", ""),
                     json.dumps(m["messages"]) if m.get("messages") else None, m.get("abi", m.get("arch", "")),
                     m.get("maintainer", ""), m.get("www"), m.get("prefix", "/usr/local"), int(m.get("flatsize", 0)),
                     0 if m["name"] in tops else 1, LOGIC.get(m.get("licenselogic", "single"), 1), now))
    pid = cur.lastrowid
    for nom, d in (m.get("deps") or {}).items():
        c.execute("INSERT INTO deps (origin,name,version,package_id) VALUES (?,?,?,?)", (d.get("origin", ""), nom, d.get("version", ""), pid))
    for path, v in (m.get("files") or {}).items():
        if isinstance(v, dict):
            c.execute("INSERT OR REPLACE INTO files (path,sha256,uname,gname,perm,fflags,mtime,symlink_target,package_id) VALUES (?,?,?,?,?,0,?,NULL,?)",
                      (path, v.get("sum"), v.get("uname"), v.get("gname"), int(v.get("perm", "0644"), 8), v.get("mtime"), pid))
        else:
            c.execute("INSERT OR REPLACE INTO files (path,sha256,uname,gname,perm,fflags,mtime,symlink_target,package_id) VALUES (?,?,NULL,NULL,NULL,0,NULL,NULL,?)", (path, v if v != "-" else None, pid))
    for path, v in (m.get("directories") or {}).items():
        d = v if isinstance(v, dict) else {}
        did = c.execute("SELECT id FROM directories WHERE path=?", (path,)).fetchone()
        did = did[0] if did else c.execute("INSERT INTO directories (path,uname,gname,perm,fflags) VALUES (?,?,?,?,0)", (path, d.get("uname", "root"), d.get("gname", "wheel"), int(d.get("perm", "0755"), 8))).lastrowid
        c.execute("INSERT OR IGNORE INTO pkg_directories (package_id,directory_id,try) VALUES (?,?,0)", (pid, did))
    for cat in m.get("categories") or []:
        c.execute("INSERT OR IGNORE INTO pkg_categories VALUES (?,?)", (pid, ident("categories", "name", cat)))
    for lic in m.get("licenses") or []:
        c.execute("INSERT OR IGNORE INTO pkg_licenses VALUES (?,?)", (pid, ident("licenses", "name", lic)))
    for k, v in (m.get("options") or {}).items():
        c.execute("INSERT OR IGNORE INTO pkg_option VALUES (?,?,?)", (pid, ident("option", "option", k, "option_id"), v))
    for k, v in (m.get("annotations") or {}).items():
        c.execute("INSERT OR IGNORE INTO pkg_annotation VALUES (?,?,?)", (pid, ident("annotation", "annotation", k, "annotation_id"), ident("annotation", "annotation", str(v), "annotation_id")))
    for chave, table in (("shlibs_provided", "pkg_shlibs_provided"), ("shlibs_required", "pkg_shlibs_required"),
                         ("shlibs_provided_ignore", "pkg_shlibs_provided_ignore"), ("shlibs_required_ignore", "pkg_shlibs_required_ignore")):
        for s in m.get(chave) or []:
            c.execute("INSERT OR IGNORE INTO %s VALUES (?,?)" % table, (pid, ident("shlibs", "name", s)))
    for u in m.get("users") or []:
        c.execute("INSERT OR IGNORE INTO pkg_users VALUES (?,?)", (pid, ident("users", "name", u)))
    for g in m.get("groups") or []:
        c.execute("INSERT OR IGNORE INTO pkg_groups VALUES (?,?)", (pid, ident("groups", "name", g)))
    for nom, txt in (m.get("scripts") or {}).items():
        if nom in SCRIPTS:
            c.execute("INSERT OR IGNORE INTO pkg_script VALUES (?,?,?)", (pid, SCRIPTS.index(nom), ident("script", "script", txt, "script_id")))
    for nom, lst in (m.get("lua_scripts") or {}).items():
        if nom in SCRIPTS:
            for txt in lst:
                c.execute("INSERT OR IGNORE INTO pkg_lua_script VALUES (?,?,?)", (pid, ident("lua_script", "lua_script", txt, "lua_script_id"), SCRIPTS.index(nom)))
    n += 1
c.commit()
c.execute("VACUUM")
c.close()
print(n, "paquets enregistrés,", os.path.getsize(sortie) // 1024, "Ko")
