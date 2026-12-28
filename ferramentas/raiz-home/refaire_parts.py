import hashlib, os, subprocess, sys
ISO = "/home/claude/pouiso/pouos-0.1-universal.iso"; OUT = "/home/claude/envio/lot1212"
parts = {int(a): (int(b), int(c)) for a, b, c in (l.split() for l in open("/tmp/parts.txt"))}
for n in map(int, sys.argv[1:]):
    off, cnt = parts[n]
    piece = os.path.join(OUT, "pouos-0.1-universal.iso.piece%02d" % n)
    with open(ISO, "rb") as f, open(piece, "wb") as o:
        f.seek(off); r = cnt
        while r:
            b = f.read(min(r, 8 << 20)); o.write(b); r -= len(b)
    out = os.path.join(OUT, "pouos-0.1-universal.part%02d.tar.xz" % n)
    subprocess.run("tar -C %s -cf - %s | xz -T2 -3 -c > %s" % (OUT, os.path.basename(piece), out), shell=True, check=True)
    os.unlink(piece)
    print(n, off, cnt, os.path.getsize(out), hashlib.sha256(open(out, "rb").read()).hexdigest(), flush=True)
