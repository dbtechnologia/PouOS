import importlib.machinery, json, sys
g = importlib.machinery.SourceFileLoader("ie", "/home/claude/pou-build/tools/isoedit.py").load_module()
ISO="/home/claude/pouiso/pouos-0.1-universal.iso"
poser=[]
with open(ISO,"rb") as f:
    z=g.Zone(f)
    for ed in ("amd64","i386"):
        v=z.v386 if ed=="i386" else g.Vue(f,0)
        for L in ("/usr/local/etc/pou/precharge-demarrage.list","/usr/local/share/pou/bootcache.list"):
            r,_=g.trouver(v,L)
            if r is None: print("ausente",ed,L); continue
            pos,rec,ext,t=r; txt=v.lire(ext,(t+2047)//2048)[:t].decode()
            lignes=[l for l in txt.split("\n") if l]
            pos_={}
            for l in lignes:
                try: rr,_=g.trouver(v,l)
                except Exception: rr=None
                pos_[l]=(v.off+rr[2]*2048) if rr else float("inf")
            tri=sorted(lignes,key=lambda l:(pos_[l],lignes.index(l)))
            # ordre physique sur le support : une seule passe de lecture, de la tête vers la fin
            out="\n".join(tri)+"\n"
            nom=f"{ed}-{L.split('/')[-1]}"; open(nom,"w").write(out)
            print(ed,L,len(lignes),"entradas; ausentes",sum(1 for x in pos_.values() if x==float('inf')),"mudou" if tri!=lignes else "igual")
            poser.append([ed,L,"/home/claude/w16/listes/"+nom,None])
json.dump({"agrandir_mio":0,"poser":poser},open("plano-listes.json","w"))
