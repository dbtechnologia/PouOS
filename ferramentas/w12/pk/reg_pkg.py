import sys, json, sqlite3, subprocess, urllib.parse, os, time
repo, dbs, names = sys.argv[1], sys.argv[2].split(","), sys.argv[3].split(",")
base = "https://pkg.freebsd.org/%s/quarterly/" % repo
subprocess.run(["curl", "-sS", "--fail", "-o", "ps.pkg", base + "packagesite.pkg"], check=True)
idx = {}
for l in subprocess.run(["bsdtar", "-xOf", "ps.pkg", "packagesite.yaml"], capture_output=True, text=True).stdout.splitlines():
    d = json.loads(l)
    if d["name"] in names: idx[d["name"]] = d
os.unlink("ps.pkg")
mans = {}
for n in names:
    d = idx[n]; f = "%s-%s.pkg" % (repo.replace(":", "_"), n)
    if not os.path.exists(f):
        subprocess.run(["curl", "-sS", "--fail", "-o", f, base + urllib.parse.quote(d["repopath"])], check=True)
    mans[n] = json.loads(subprocess.run(["bsdtar", "-xOf", f, "+MANIFEST"], capture_output=True, text=True).stdout)
for db in dbs:
    c = sqlite3.connect(db)
    for n in names:
        if c.execute("select 1 from packages where name=?", (n,)).fetchone():
            print(db, n, "déjà"); continue
        m = mans[n]
        cur = c.execute("insert into packages(origin,name,version,comment,desc,arch,maintainer,www,prefix,flatsize,automatic,locked,licenselogic,time,vital) values(?,?,?,?,?,?,?,?,?,?,0,0,?,?,0)",
            (m["origin"], m["name"], m["version"], m["comment"], m.get("desc", ""), m["arch"], m["maintainer"], m.get("www", ""),
             m.get("prefix", "/usr/local"), m.get("flatsize", 0), {"single": 1, "or": 124, "and": 38}.get(m.get("licenselogic", "single"), 1), int(time.time())))
        pid = cur.lastrowid
        for p, h in (m.get("files") or {}).items():
            c.execute("insert or ignore into files(path,sha256,package_id) values(?,?,?)", (p, h.get("sum") if isinstance(h, dict) else h, pid))
        print(db, n, m["version"], "enregistré", len(m.get("files") or {}), "fichiers")
    c.commit(); c.close()
