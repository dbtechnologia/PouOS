import json, os, sys
from PIL import Image, ImageDraw, ImageFont
src=open('/home/claude/pou-build/tools/icones-boot.py').read()
OUT=sys.argv[1]; POLICE="/root/.fonts/Inter-SemiBold.ttf"; POLICE_JA="/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc"
ns={"OUT":OUT,"Image":Image,"ImageDraw":ImageDraw,"ImageFont":ImageFont,"os":os}
exec(src[src.index("S = 4"):src.index("# Démarrer pouOS")], ns)
exec(src[src.index("def etiquette"):src.index("GRANDS = {")], ns)
carre, fin, ligne, pou, etiquette = ns["carre"], ns["fin"], ns["ligne"], ns["pou"], ns["etiquette"]
S=ns["S"]; BLANC=ns["BLANC"]
# Système installé : disque + pou
im, d = carre((88, 86, 214, 255))
pou(d, 64, 44, 2.3)
d.rounded_rectangle([28 * S, 76 * S, 100 * S, 102 * S], radius=7 * S, outline=BLANC, width=7 * S)
d.ellipse([84 * S, 85 * S, 92 * S, 93 * S], fill=BLANC)
fin(im, "pou-installe")
# Support d'installation : clé USB
im, d = carre((232, 128, 46, 255))
d.rounded_rectangle([42 * S, 52 * S, 86 * S, 106 * S], radius=8 * S, outline=BLANC, width=7 * S)
d.rectangle([52 * S, 24 * S, 76 * S, 52 * S], outline=BLANC, width=6 * S)
d.rectangle([57 * S, 32 * S, 62 * S, 38 * S], fill=BLANC); d.rectangle([66 * S, 32 * S, 71 * S, 38 * S], fill=BLANC)
ligne(d, [(64, 66), (64, 92)], 6); ligne(d, [(54, 82), (64, 93), (74, 82)], 6)
fin(im, "pou-media")
T=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"boot-textes.json")))
for lang in T["ordre"]:
    t=T["textes"][lang]; pol = POLICE_JA if lang=="ja" else POLICE
    dd=os.path.join(OUT,lang); os.makedirs(dd,exist_ok=True)
    etiquette("pou-installe", t["installe"], 128, pol, 11, 78).save(f"{dd}/installe.png")
    etiquette("pou-media", t["media"], 128, pol, 11, 78).save(f"{dd}/media.png")
print("ok")
