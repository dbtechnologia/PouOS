"""Refait les parties demandées dans envio/lotfull et vérifie le sha256 du manifeste-1212."""
import hashlib, os, subprocess, sys, shutil
ISO = "/home/claude/pouiso/pouos-0.1-universal.iso"; OUT = "/home/claude/envio/lotfull"
parts = {int(a): (int(b), int(c)) for a, b, c in (l.split() for l in open("/tmp/parts.txt"))}
man = {int(l.split("|")[0]): l.strip().split("|") for l in open("/home/claude/envio/manifeste-1212.txt") if l.strip()}
for n in map(int, sys.argv[1:]):
    out = os.path.join(OUT, "pouos-0.1-universal.part%02d.tar.xz" % n)
    src = "/home/claude/envio/lot1212/pouos-0.1-universal.part%02d.tar.xz" % n
    if os.path.exists(src):
        shutil.copy(src, out)
    else:
        off, cnt = parts[n]
        piece = os.path.join(OUT, "pouos-0.1-universal.iso.piece%02d" % n)
        with open(ISO, "rb") as f, open(piece, "wb") as o:
            f.seek(off); r = cnt
            while r:
                b = f.read(min(r, 8 << 20)); o.write(b); r -= len(b)
        subprocess.run("tar -C %s -cf - %s | xz -T2 -3 -c > %s" % (OUT, os.path.basename(piece), out), shell=True, check=True)
        os.unlink(piece)
    h = hashlib.sha256(open(out, "rb").read()).hexdigest()
    print(n, os.path.getsize(out), "OK" if h == man[n][3] else "DIFERENTE " + h, flush=True)
