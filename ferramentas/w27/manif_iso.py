# Manifeste de la ISO de 16/12 (édition amd64 ou i386) : chemin \t taille \t sha256 (ou "L" pour lien symbolique)
import sys, hashlib, importlib.machinery
g = importlib.machinery.SourceFileLoader("ie", "/home/claude/pou-build/tools/isoedit.py").load_module()
ISO = "/home/claude/pouiso/pouos-0.1-universal.iso"
# noms longs (CE) : combina.lire_bloc attend un fichier ; accepter aussi une Vue (édition i386 incluse)
_gl = g.rm_nom.__globals__ if hasattr(g, "rm_nom") else None
if _gl is None:
    import combina as _c; _gl = _c.__dict__
_orig = _gl["lire_bloc"]
_gl["lire_bloc"] = lambda f, n: f.lire(n, 1) if hasattr(f, "lire") else _orig(f, n)
ed, out = sys.argv[1], sys.argv[2]
cache = {}
n = 0
with open(ISO, "rb") as f, open(out, "w") as o:
    z = g.Zone(f); v = z.v386 if ed == "i386" else g.Vue(f, 0)
    r, _ = g.trouver(v, "/"); pos, rec, ext, t = r
    pile = [("", ext, t)]
    while pile:
        path, e, sz = pile.pop()
        d = v.lire(e, (sz + 2047) // 2048)[:sz]
        for i, rr in g.entrees(d):
            if rr[32] == 1 and rr[33] in (0, 1):
                continue
            nom = g.nom_rec(v, rr); ee = g.both32(2, rr); ss = g.both32(10, rr)
            p = path + "/" + nom
            if rr[25] & 2:
                pile.append((p, ee, ss)); continue
            susp = bytes(rr[33 + rr[32]:])
            if ss == 0 and b"SL" in susp:
                o.write(f"{p}\t0\tL\n"); continue
            k = (ee, ss)
            if k not in cache:
                h = hashlib.sha256(); rest = ss; blk = ee
                while rest > 0:
                    nb = min(4096, (rest + 2047) // 2048)
                    b = v.lire(blk, nb)[:min(rest, nb * 2048)]
                    h.update(b); rest -= len(b); blk += nb
                cache[k] = h.hexdigest()
            o.write(f"{p}\t{ss}\t{cache[k]}\n"); n += 1
            if n % 20000 == 0:
                print(ed, n, flush=True)
print(ed, "fim", n, flush=True)
