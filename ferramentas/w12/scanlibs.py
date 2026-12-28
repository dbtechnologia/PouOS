import sys, subprocess, importlib.machinery, os, tempfile
g=importlib.machinery.SourceFileLoader("ie","/home/claude/pou-build/tools/isoedit.py").load_module()
ed=sys.argv[1]; f=open('/home/claude/pouiso/pouos-0.1-universal.iso','rb'); z=g.Zone(f); v=z.v386 if ed=="i386" else g.Vue(f,0)
def ls(d):
    r,_=g.trouver(v,d)
    if r is None: return []
    pos,rec,ext,t=r; data=v.lire(ext,(t+2047)//2048)[:t]; out=[]
    for i,rr in g.entrees(data):
        if rr[32]==1 and rr[33] in (0,1): continue
        if rr[25]&2: continue
        try: out.append((g.nom_rec(v,rr), int.from_bytes(rr[2:6],'little'), int.from_bytes(rr[10:14],'little')))
        except Exception: pass
    return out
libdirs=["/lib","/usr/lib","/usr/local/lib","/usr/local/llvm19/lib","/usr/lib/compat","/usr/local/lib/qt6","/usr/local/lib/qt5"]
have=set()
for d in libdirs: have.update(n for n,_,_ in ls(d))
miss={}
for d in ["/usr/local/bin","/usr/local/sbin","/usr/local/lib","/usr/local/libexec"]:
    for n,e,t in ls(d):
        if t<64: continue
        b=v.lire(e,1)[:4]
        if b!=b"\x7fELF": continue
        data=v.lire(e,(t+2047)//2048)[:t]
        tf=tempfile.NamedTemporaryFile(delete=False); tf.write(data); tf.close()
        out=subprocess.run(["readelf","-d",tf.name],capture_output=True,text=True).stdout; os.unlink(tf.name)
        rp="RPATH" in out or "RUNPATH" in out
        for l in out.splitlines():
            if "NEEDED" in l:
                x=l.split("[")[1].split("]")[0]
                if x not in have and not rp: miss.setdefault(x,[]).append(d+"/"+n)
for k,vv in sorted(miss.items()): print(k, len(vv), vv[:4])
