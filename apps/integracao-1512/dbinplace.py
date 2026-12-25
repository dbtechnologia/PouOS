"""dbinplace.py : atualiza no lugar (mesmo extent) o local.sqlite das 2 cópias i386 com o novo hash do lançador do Directeur"""
import hashlib, importlib.machinery, shutil, sqlite3, os
g = importlib.machinery.SourceFileLoader("ie", "/home/claude/pou-build/tools/isoedit.py").load_module()
ISO = "/home/claude/pouiso/pouos-0.1-universal.iso"; BLK = 2048
h = hashlib.sha256(open("/home/claude/apps1512/stage-i386fix/directeur", "rb").read()).hexdigest()
for ch, local in (("/var/db/pkg/local.sqlite", "db/i386-var.new"), ("/conf/base/var/db/pkg/local.sqlite", "db/i386-conf.new")):
    novo = local + ".fix"; shutil.copy(local, novo)
    c = sqlite3.connect(novo); c.execute("update files set sha256=? where path='/usr/local/bin/directeur'", (h,)); c.commit(); c.close()
    a, b = open(local, "rb").read(), open(novo, "rb").read()
    assert len(a) == len(b), (len(a), len(b))
    with open(ISO, "r+b") as f:
        z = g.Zone(f); v = z.v386
        (pos, rec, ext, taille), _ = g.trouver(v, ch)
        assert taille == len(a) and v.lire(ext, (taille + BLK - 1) // BLK)[:taille] == a
        n = 0
        for o in range(0, len(b), BLK):
            if a[o:o + BLK] != b[o:o + BLK]:
                v.ecrire(ext * BLK + o, b[o:o + BLK]); n += 1
        f.flush()
        assert v.lire(ext, (taille + BLK - 1) // BLK)[:taille] == b
    os.replace(novo, local)
    print(ch, "blocos alterados no lugar:", n)
