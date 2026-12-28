"""Découpe l'ISO en parties .tar.xz de 190 Mo au plus, par lots (l'espace disque est limité).
   python3 empacotar.py LOT_MAX_OCTETS   -> produit les parties suivantes dans /home/claude/envio/lot/, met à jour
   /home/claude/envio/etat.json (offset suivant, numéro suivant) et /home/claude/envio/manifeste.txt"""
import hashlib, json, os, subprocess, sys
ISO = "/home/claude/pouiso/pouos-0.1-universal.iso"
SORTIE = "/home/claude/envio/lot"; ETAT = "/home/claude/envio/etat.json"; MAN = "/home/claude/envio/manifeste.txt"
LIMITE = 190_000_000
TAILLE = os.path.getsize(ISO)
os.makedirs(SORTIE, exist_ok=True)
etat = json.load(open(ETAT)) if os.path.exists(ETAT) else {"offset": 0, "n": 0, "bloc": 384 << 20}
lot_max = int(sys.argv[1]); fait = 0
LIM_OFF = int(sys.argv[2]) if len(sys.argv) > 2 else TAILLE   # ne pas dépasser cet octet (zone encore modifiable)
THR = sys.argv[3] if len(sys.argv) > 3 else "2"


def partie(n, off, cnt):
    nom_p = "pouos-0.1-universal.iso.piece%02d" % n
    raw = os.path.join(SORTIE, nom_p)
    with open(ISO, "rb") as f, open(raw, "wb") as o:
        f.seek(off); reste = cnt
        while reste:
            b = f.read(min(reste, 8 << 20)); o.write(b); reste -= len(b)
    out = os.path.join(SORTIE, "pouos-0.1-universal.part%02d.tar.xz" % n)
    subprocess.run("tar -C %s -cf - %s | nice -n 15 xz -T%s -3 -c > %s" % (SORTIE, nom_p, THR, out), shell=True, check=True)
    os.unlink(raw)
    return out


while etat["offset"] < min(TAILLE, LIM_OFF) and fait < lot_max:
    n, off = etat["n"], etat["offset"]
    cnt = min(etat["bloc"], min(TAILLE, LIM_OFF) - off)
    while True:
        out = partie(n, off, cnt)
        if os.path.getsize(out) <= LIMITE or cnt <= (16 << 20):
            break
        taille_c = os.path.getsize(out); os.unlink(out)
        cnt = max(16 << 20, int(cnt * (LIMITE * 0.97) / taille_c) // (1 << 20) * (1 << 20))   # morceau ajusté à 190 Mo
    h = hashlib.sha256(open(out, "rb").read()).hexdigest()
    with open(MAN, "a") as m:
        m.write("%02d|%s|%d|%s\n" % (n, os.path.basename(out), os.path.getsize(out), h))
    etat["offset"] = off + cnt; etat["n"] = n + 1
    # morceau suivant : on reprend une grande taille si celui-ci s'est bien compressé
    etat["bloc"] = (384 << 20) if os.path.getsize(out) < LIMITE // 2 else cnt
    json.dump(etat, open(ETAT, "w"))
    fait += os.path.getsize(out)
    print("partie %02d : %d octets bruts depuis %d -> %d" % (n, cnt, off, os.path.getsize(out)), flush=True)
print("FIN" if etat["offset"] >= TAILLE else "LOT", etat)
