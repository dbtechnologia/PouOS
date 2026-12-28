import sys, re, importlib.machinery
g = importlib.machinery.SourceFileLoader("ie", "/home/claude/pou-build/tools/isoedit.py").load_module()
ISO="/home/claude/pouiso/pouos-0.1-universal.iso"
def walk(v, path, ext, t, out, maxsize):
    d=v.lire(ext,(t+2047)//2048)[:t]
    for i,rr in g.entrees(d):
        if rr[32]==1 and rr[33] in (0,1): continue
        n=g.nom_rec(v,rr); e=g.both32(2,rr); sz=g.both32(10,rr); p=path.rstrip('/')+'/'+n
        if rr[25]&2: walk(v,p,e,sz,out,maxsize)
        else: out.append((p,e,sz))
if __name__=="__main__":
    ed=sys.argv[1]; pat=re.compile(sys.argv[2].encode(), re.I); roots=sys.argv[3:]
    with open(ISO,"rb") as f:
        z=g.Zone(f); v=z.v386 if ed=="i386" else g.Vue(f,0)
        for root in roots:
            try:
                r,_=g.trouver(v,root)
            except Exception as ex:
                print("ERRO", root, ex, file=sys.stderr); continue
            if r is None: continue
            pos,rec,ext,t=r; out=[]
            if rec[25]&2:
                try: walk(v,root,ext,t,out,0)
                except Exception as ex: print("ERRO", root, ex, file=sys.stderr)
            else: out=[(root,ext,t)]
            for p,e,sz in out:
                if sz==0 or sz>3_000_000: continue
                b=v.lire(e,(sz+2047)//2048)[:sz]
                for m in pat.finditer(b):
                    print(p, b[max(0,m.start()-30):m.end()+20].replace(b'\n',b' ')[:110])
