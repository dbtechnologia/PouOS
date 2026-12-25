"""Parties reproductibles (tar sans date ni propriétaire variables) : une même partie redonne toujours le même fichier."""
import hashlib, os, subprocess, sys
ISO = "/home/claude/pouiso/pouos-0.1-universal.iso"; OUT = "/home/claude/envio/lot1612"
os.makedirs(OUT, exist_ok=True)
parts = {int(a): (int(b), int(c)) for a, b, c in (l.split() for l in open("/tmp/parts.txt"))}
for n in map(int, sys.argv[1:]):
    off, cnt = parts[n]
    piece = os.path.join(OUT, "pouos-1.0-universal.iso.piece%02d" % n)
    with open(ISO, "rb") as f, open(piece, "wb") as o:
        f.seek(off); r = cnt
        while r:
            b = f.read(min(r, 8 << 20)); o.write(b); r -= len(b)
    os.utime(piece, (1765497600, 1765497600)); os.chmod(piece, 0o644)
    out = os.path.join(OUT, "pouos-1.0-universal.part%02d.tar.xz" % n)
    subprocess.run("tar -C %s --format=gnu --mtime=@1765497600 --owner=0 --group=0 --numeric-owner -cf - %s | xz -T2 -3 -c > %s"
                   % (OUT, os.path.basename(piece), out), shell=True, check=True)
    os.unlink(piece)
    h = hashlib.sha256(open(out, "rb").read()).hexdigest()
    with open("/home/claude/envio/manifeste-1612.txt", "a") as m:
        m.write("%02d|%s|%d|%s\n" % (n, os.path.basename(out), os.path.getsize(out), h))
    print(n, os.path.getsize(out), h[:12], flush=True)
