import sys, importlib.machinery
g = importlib.machinery.SourceFileLoader("ie", "/home/claude/pou-build/tools/isoedit.py").load_module()
iso="/home/claude/pouiso/pouos-0.1-universal.iso"
ed, base, depth = sys.argv[1], sys.argv[2], int(sys.argv[3])
f=open(iso,"rb"); z=g.Zone(f); v = z.v386 if ed=="i386" else g.Vue(f,0)
res=[]
def walk(ext,t,path,d):
    tot=0
    data=v.lire(ext,(t+2047)//2048)[:t]
    for i,r in g.entrees(data):
        if r[32]==1 and r[33] in (0,1): continue
        e=int.from_bytes(r[2:6],'little'); s=int.from_bytes(r[10:14],'little')
        try: n=g.nom_rec(v,r)
        except Exception: n="?"
        if r[25]&2:
            sub=walk(e,s,path+"/"+n,d+1); tot+=sub
            if d<depth: res.append((sub,path+"/"+n))
        else: tot+=s
    return tot
r,_=g.trouver(v,base); pos,rec,ext,t=r
print(walk(ext,t,base,0)//2**20,"MiB total")
for s,p in sorted(res)[-15:]: print(s//2**20,p)
