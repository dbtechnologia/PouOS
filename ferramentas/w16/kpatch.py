import importlib.machinery, os
from elftools.elf.elffile import ELFFile
g = importlib.machinery.SourceFileLoader("ie", "/home/claude/pou-build/tools/isoedit.py").load_module()
ISO="/home/claude/pouiso/pouos-0.1-universal.iso"; BLK=2048
novo=open("/home/claude/w16/vtlogo.bin","rb").read(); assert len(novo)==7227
for ed,local in (("amd64","/tmp/kern64"),("i386","/tmp/kern32")):
    e=ELFFile(open(local,"rb"))
    sym=e.get_section_by_name(".symtab").get_symbol_by_name("vt_logo_image")[0]
    addr=sym["st_value"]; assert sym["st_size"]==7227
    for s in e.iter_sections():
        a=s["sh_addr"]
        if a and a<=addr<a+s["sh_size"] and s["sh_type"]!="SHT_NOBITS": off=s["sh_offset"]+addr-a; break
    w=e.get_section_by_name(".symtab").get_symbol_by_name("vt_logo_width")[0]
    with open(ISO,"r+b") as f:
        z=g.Zone(f); v=z.v386 if ed=="i386" else g.Vue(f,0)
        (pos,rec,ext,t),_=g.trouver(v,"/boot/kernel/kernel")
        k=v.lire(ext,(t+BLK-1)//BLK)[:t]; assert k==open(local,"rb").read()
        assert k[off:off+7227]!=novo
        v.ecrire(ext*BLK+off, novo); f.flush()
        k2=v.lire(ext,(t+BLK-1)//BLK)[:t]
        assert k2[off:off+7227]==novo and k2[:off]==k[:off] and k2[off+7227:]==k[off+7227:]
        print(ed,"logo do núcleo trocado no lugar, deslocamento",hex(off))
