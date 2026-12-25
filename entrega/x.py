import sys, importlib.machinery
g = importlib.machinery.SourceFileLoader("ie", "/home/claude/pou-build/tools/isoedit.py").load_module()
iso="/home/claude/pouiso/pouos-0.1-universal.iso"
ed, chemin = sys.argv[1], sys.argv[2]
with open(iso,"rb") as f:
    z=g.Zone(f); v = z.v386 if ed=="i386" else g.Vue(f,0)
    r,_=g.trouver(v,chemin)
    if r is None: print("ABSENT",chemin,file=sys.stderr); sys.exit(1)
    pos,rec,ext,t=r
    if len(sys.argv)>3 and sys.argv[3]=="ls":
        d=v.lire(ext,(t+2047)//2048)[:t]
        for i,rr in g.entrees(d):
            if rr[32]==1 and rr[33] in (0,1): continue
            print(g.nom_rec(v,rr))
    else:
        sys.stdout.buffer.write(v.lire(ext,(t+2047)//2048)[:t])
