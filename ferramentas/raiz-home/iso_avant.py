"""Vue de l'ISO telle qu'elle était AVANT les écritures du journal (annulation virtuelle, sans toucher à l'ISO).
   python3 iso_avant.py JOURNAL CHEMIN_ISO EDITION FICHIER_DANS_ISO SORTIE"""
import pickle, sys, os, bisect, importlib.machinery
g = importlib.machinery.SourceFileLoader("ie", "/home/claude/pou-build/tools/isoedit.py").load_module()


class Avant:
    def __init__(self, iso, journal):
        self.f = open(iso, "rb"); self.name = iso
        self.ent = []   # (pos, old, ordre)
        with open(journal, "rb") as j:
            i = 0
            while True:
                try:
                    pos, old, taille = pickle.load(j)
                except EOFError:
                    break
                if i == 0:
                    self.taille = taille
                self.ent.append((pos, old, i)); i += 1
        self.ent.sort(key=lambda e: e[0])
        self.debuts = [e[0] for e in self.ent]
        self.maxlen = max((len(e[1]) for e in self.ent), default=0)
        self.cur = 0

    def seek(self, p, w=0):
        self.cur = p if w == 0 else (self.cur + p if w == 1 else self.taille + p)

    def tell(self):
        return self.cur

    def read(self, n=-1):
        if n < 0:
            n = self.taille - self.cur
        n = max(0, min(n, self.taille - self.cur))
        self.f.seek(self.cur); b = bytearray(self.f.read(n)); b += b"\0" * (n - len(b))
        a, z = self.cur, self.cur + n
        lo = bisect.bisect_left(self.debuts, a - self.maxlen)
        hi = bisect.bisect_right(self.debuts, z)
        touches = [e for e in self.ent[lo:hi] if e[0] < z and e[0] + len(e[1]) > a]
        for pos, old, _ in sorted(touches, key=lambda e: -e[2]):   # du plus récent au plus ancien : l'original reste
            s = max(pos, a); t = min(pos + len(old), z)
            b[s - a:t - a] = old[s - pos:t - pos]
        self.cur += n
        return bytes(b)


if __name__ == "__main__":
    jn, iso, ed, chemin, sortie = sys.argv[1:6]
    v0 = Avant(iso, jn)
    z = g.Zone(v0)
    v = g.Vue(v0, 0) if ed == "amd64" else z.v386
    r, _ = g.trouver(v, chemin)
    if not r:
        print("ABSENT", chemin); sys.exit(1)
    pos, rec, ext, t = r
    open(sortie, "wb").write(v.lire(ext, (t + 2047) // 2048)[:t])
    print("ok", chemin, t)
