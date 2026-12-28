import sys, numpy as np
from PIL import Image, ImageDraw, ImageFont
OUT="."
exec(open('/home/claude/pou-build/tools/icones-boot.py').read().split("GRANDS = {")[0].split("# --- Icônes étiquetées")[1].split("TEXTES = json")[0]) if False else None
src=open('/home/claude/pou-build/tools/icones-boot.py').read()
fn=src[src.index("def etiquette"):src.index("GRANDS = {")]
exec(fn)
ref=np.asarray(Image.open(sys.argv[2]).convert("RGBA")).astype(int)
for p in sys.argv[3:]:
    try:
        im=etiquette("pou-demarrer", sys.argv[1], 128, p, 11, 78)
        print(round(np.abs(np.asarray(im).astype(int)-ref).mean(),3), p)
    except Exception as e: print("ERR",p,e)
