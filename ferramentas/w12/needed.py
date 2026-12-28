import sys, subprocess, importlib.machinery, os, tempfile
g=importlib.machinery.SourceFileLoader("ie","/home/claude/pou-build/tools/isoedit.py").load_module()
ed=sys.argv[1]; f=open('/home/claude/pouiso/pouos-0.1-universal.iso','rb'); z=g.Zone(f); v=z.v386 if ed=="i386" else g.Vue(f,0)
def ls(d):
    r,_=g.trouver(v,d)
    if r is None: return []
    pos,rec,ext,t=r; data=v.lire(ext,(t+2047)//2048)[:t]; out=[]
    for i,rr in g.entrees(data):
        if rr[32]==1 and rr[33] in (0,1): continue
        try: out.append(g.nom_rec(v,rr))
        except Exception: pass
    return out
def lire(p):
    r,_=g.trouver(v,p); pos,rec,ext,t=r; return v.lire(ext,(t+2047)//2048)[:t]
dirs=["/lib","/usr/lib","/usr/local/lib","/usr/local/lib/evolution","/usr/local/lib/evolution-data-server","/usr/local/llvm19/lib","/usr/lib/compat"]
have=set()
for d in dirs: have.update(ls(d))
todo=list(sys.argv[2:]); seen=set(); missing={}
while todo:
    p=todo.pop()
    if p in seen: continue
    seen.add(p)
    try: b=lire(p)
    except Exception: print("cannot read",p); continue
    tf=tempfile.NamedTemporaryFile(delete=False); tf.write(b); tf.close()
    out=subprocess.run(["readelf","-d",tf.name],capture_output=True,text=True).stdout; os.unlink(tf.name)
    for l in out.splitlines():
        if "NEEDED" in l:
            n=l.split("[")[1].split("]")[0]
            if n not in have: missing.setdefault(n,[]).append(p)
            else:
                for d in dirs:
                    if n in ls(d): todo.append(d+"/"+n); break
print("MISSING:",missing if missing else "none")
