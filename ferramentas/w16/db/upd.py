import sqlite3, hashlib, json, shutil, os, importlib.machinery
g = importlib.machinery.SourceFileLoader("ie", "/home/claude/pou-build/tools/isoedit.py").load_module()
ISO="/home/claude/pouiso/pouos-0.1-universal.iso"; BLK=2048
p=json.load(open("../plan/plano.json"))["poser"]
import sys
for ed in sys.argv[1:]:
    mods={x[1]:hashlib.sha256(open(x[2],"rb").read()).hexdigest() for x in p if x[0]==ed}
    for ch,local in [x for x in (("/var/db/pkg/local.sqlite",f"{ed}-var.sqlite"),("/conf/base/var/db/pkg/local.sqlite",f"{ed}-conf.sqlite")) if not (ed=="amd64" and "var" in x[1])]:
        novo=local+".novo"; shutil.copy(local,novo)
        c=sqlite3.connect(novo); n=0
        for path,h in mods.items():
            n+=c.execute("update files set sha256=? where path=?",(h,path)).rowcount
        c.commit(); c.close()
        a,b=open(local,"rb").read(),open(novo,"rb").read()
        assert len(a)==len(b),(ch,len(a),len(b))
        with open(ISO,"r+b") as f:
            z=g.Zone(f); v=z.v386 if ed=="i386" else g.Vue(f,0)
            (pos,rec,ext,t),_=g.trouver(v,ch); cur=v.lire(ext,(t+BLK-1)//BLK)[:t]
            if cur==b: print(ed,ch,"já atualizado (mesmos blocos que a outra cópia)"); os.replace(novo,local); continue
            assert t==len(a) and cur==a
            k=0
            for o in range(0,len(b),BLK):
                if a[o:o+BLK]!=b[o:o+BLK]: v.ecrire(ext*BLK+o,b[o:o+BLK]); k+=1
            f.flush(); assert v.lire(ext,(t+BLK-1)//BLK)[:t]==b
        os.replace(novo,local); print(ed,ch,"linhas",n,"blocos",k)
