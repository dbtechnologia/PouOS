#!/usr/bin/env python3
"""Dessine les icônes et le fond du menu de démarrage graphique pouOS (rEFInd).
Usage : icones-boot.py dossier_sortie police_bold.ttf police_japonaise.otf

Produit les symboles (dossier_sortie/*.png), puis pour chaque langue un dossier
dossier_sortie/<langue>/ avec les icônes ÉTIQUETÉES : le nom est dessiné sous le
symbole, il reste donc toujours visible, à la souris comme au clavier.
"""
import json, math, os, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter

OUT, POLICE, POLICE_JA = sys.argv[1], sys.argv[2], sys.argv[3]
S = 4                                  # sur-échantillonnage
ACCENT = (90, 100, 216)
BLANC = (255, 255, 255, 255)


def carre(couleur, taille=128):
    im = Image.new("RGBA", (taille * S, taille * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([6 * S, 6 * S, (taille - 6) * S, (taille - 6) * S], radius=28 * S, fill=couleur)
    return im, d


def fin(im, nom, taille=128):
    im.resize((taille, taille), Image.LANCZOS).save(f"{OUT}/{nom}.png")


def ligne(d, pts, w=7):
    d.line([(x * S, y * S) for x, y in pts], fill=BLANC, width=w * S, joint="curve")
    for x, y in (pts[0], pts[-1]):
        d.ellipse([(x - w / 2) * S, (y - w / 2) * S, (x + w / 2) * S, (y + w / 2) * S], fill=BLANC)


def pou(d, cx, cy, k):
    """Le pou de pouOS (même tracé que le logotype, grille 24)."""
    def P(x, y): return (cx + (x - 12) * k, cy + (y - 12.5) * k)
    w = max(4, int(1.6 * k))
    x0, y0 = P(12 - 4.2, 14.5 - 5.5); x1, y1 = P(12 + 4.2, 14.5 + 5.5)
    d.ellipse([x0 * S, y0 * S, x1 * S, y1 * S], outline=BLANC, width=w * S)
    x0, y0 = P(12 - 2.1, 6.6 - 2.1); x1, y1 = P(12 + 2.1, 6.6 + 2.1)
    d.ellipse([x0 * S, y0 * S, x1 * S, y1 * S], outline=BLANC, width=w * S)
    for a, b, c, e in [(8.2, 12.6, 15.8, 12.6), (8, 15.4, 16, 15.4), (8.7, 18.2, 15.3, 18.2),
                       (8, 12, 4.5, 10.4), (7.8, 14.6, 4, 14.6), (8.3, 17, 4.8, 19),
                       (16, 12, 19.5, 10.4), (16.2, 14.6, 20, 14.6), (15.7, 17, 19.2, 19),
                       (11, 4.7, 9.6, 2.6), (13, 4.7, 14.4, 2.6)]:
        ligne(d, [P(a, b), P(c, e)], w)


# Démarrer pouOS : le pou sur fond indigo
im, d = carre(ACCENT + (255,)); pou(d, 64, 64, 3.6); fin(im, "pou-demarrer")
# Installer : disque + flèche vers le bas
im, d = carre((47, 140, 224, 255))
ligne(d, [(64, 26), (64, 74)]); ligne(d, [(44, 56), (64, 76), (84, 56)])
d.rounded_rectangle([30 * S, 84 * S, 98 * S, 104 * S], radius=6 * S, outline=BLANC, width=7 * S)
fin(im, "pou-installer")
# Vidéo sans échec : écran + bouclier
im, d = carre((47, 168, 102, 255))
d.rounded_rectangle([24 * S, 30 * S, 104 * S, 84 * S], radius=8 * S, outline=BLANC, width=7 * S)
ligne(d, [(64, 84), (64, 100)]); ligne(d, [(46, 102), (82, 102)])
ligne(d, [(52, 57), (61, 66), (78, 47)])
fin(im, "pou-video")
# Mode texte : terminal >_
im, d = carre((42, 45, 56, 255))
ligne(d, [(36, 46), (54, 62), (36, 78)]); ligne(d, [(64, 80), (92, 80)])
fin(im, "pou-texte")
# Nettoyer : flèches circulaires + étincelle
im, d = carre((217, 146, 30, 255))
d.arc([32 * S, 32 * S, 96 * S, 96 * S], 30, 300, fill=BLANC, width=7 * S)
ligne(d, [(86, 40), (92, 52), (80, 56)])
fin(im, "pou-nettoyer")
# Langue : globe
im, d = carre((214, 72, 138, 255))
d.ellipse([30 * S, 30 * S, 98 * S, 98 * S], outline=BLANC, width=6 * S)
d.ellipse([50 * S, 30 * S, 78 * S, 98 * S], outline=BLANC, width=5 * S)
ligne(d, [(32, 64), (96, 64)], 5); ligne(d, [(38, 46), (90, 46)], 5); ligne(d, [(38, 82), (90, 82)], 5)
fin(im, "pou-langue")
# Menu texte avancé : engrenage
im, d = carre((107, 113, 131, 255))
for i in range(8):
    a = i * math.pi / 4
    ligne(d, [(64 + 26 * math.cos(a), 64 + 26 * math.sin(a)), (64 + 36 * math.cos(a), 64 + 36 * math.sin(a))], 9)
d.ellipse([38 * S, 38 * S, 90 * S, 90 * S], outline=BLANC, width=7 * S)
fin(im, "pou-options")

# Symboles des outils (éteindre, redémarrer, réglages UEFI)
im, d = carre((60, 64, 80, 255)); d.arc([36 * S, 36 * S, 92 * S, 92 * S], 300, 240, fill=BLANC, width=8 * S)
ligne(d, [(64, 28), (64, 62)], 8); fin(im, "func_shutdown")
im, d = carre((60, 64, 80, 255)); d.arc([34 * S, 34 * S, 94 * S, 94 * S], 40, 340, fill=BLANC, width=8 * S)
ligne(d, [(88, 30), (92, 46), (76, 50)], 8); fin(im, "func_reset")
im, d = carre((60, 64, 80, 255))
d.rounded_rectangle([34 * S, 40 * S, 94 * S, 88 * S], radius=6 * S, outline=BLANC, width=7 * S)
for x in (46, 58, 70, 82):
    ligne(d, [(x, 30), (x, 40)], 5); ligne(d, [(x, 88), (x, 98)], 5)
fin(im, "func_firmware")

# Sélection (halo arrondi translucide)
for nom, t in (("selection_big", 144), ("selection_small", 64)):
    im = Image.new("RGBA", (t, t), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle([0, 0, t - 1, t - 1], radius=t // 4, fill=(255, 255, 255, 70))
    im.save(f"{OUT}/{nom}.png")

# Fond : dégradé sombre pouOS, logo et nom en haut
W, H = 1920, 1080
fond = Image.new("RGB", (W, H), (18, 20, 28))
calque = Image.new("RGB", (W, H), (18, 20, 28))
dd = ImageDraw.Draw(calque)
dd.ellipse([-300, -200, 900, 800], fill=(58, 42, 78))
dd.ellipse([1100, 500, 2300, 1500], fill=(31, 51, 84))
fond = Image.blend(fond, calque.filter(ImageFilter.GaussianBlur(220)), 1.0)
d = ImageDraw.Draw(fond)
font = ImageFont.truetype(POLICE, 72)
w1 = d.textlength("pou", font=font); w2 = d.textlength("OS", font=font)
x = (W - w1 - w2) / 2
d.text((x, 150), "pou", font=font, fill=(255, 255, 255))
d.text((x + w1, 150), "OS", font=font, fill=(158, 167, 255))
fond.save(f"{OUT}/fond.png", optimize=True)

# --- Icônes étiquetées par langue -------------------------------------------
TEXTES = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "boot-textes.json")))
GRAND, PETIT = 128, 96          # big_icon_size / small_icon_size dans refind.conf


def etiquette(symbole, texte, taille, police, taille_police, sym_taille):
    im = Image.new("RGBA", (taille * 2, taille * 2), (0, 0, 0, 0))
    s_ = Image.open(f"{OUT}/{symbole}.png").convert("RGBA").resize((sym_taille * 2, sym_taille * 2), Image.LANCZOS)
    im.paste(s_, ((taille - sym_taille), 4), s_)
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(police, taille_police * 2)
    mots = texte.split(" ")
    lignes, cur = [], ""
    for m in mots:                       # au plus deux lignes
        essai = (cur + " " + m).strip()
        if d.textlength(essai, font=f) <= taille * 2 - 8 or not cur:
            cur = essai
        else:
            lignes.append(cur); cur = m
    lignes.append(cur)
    lignes = lignes[:2]
    y = sym_taille * 2 + 14
    for l in lignes:
        w = d.textlength(l, font=f)
        d.text(((taille * 2 - w) / 2 + 2, y + 2), l, font=f, fill=(0, 0, 0, 150))   # ombre
        d.text(((taille * 2 - w) / 2, y), l, font=f, fill=(255, 255, 255, 255))
        y += int(taille_police * 2.5)
    return im.resize((taille, taille), Image.LANCZOS)


GRANDS = {"live": "pou-demarrer", "normal": "pou-demarrer", "installer": "pou-installer", "video": "pou-video",
          "texte": "pou-texte", "nettoyer": "pou-nettoyer", "langue": "pou-langue", "avance": "pou-options"}
PETITS = {"eteindre": "func_shutdown", "redemarrer": "func_reset", "firmware": "func_firmware"}
for lang in TEXTES["ordre"]:
    t = TEXTES["textes"][lang]
    pol = POLICE_JA if lang == "ja" else POLICE
    dd = os.path.join(OUT, lang); os.makedirs(dd, exist_ok=True)
    for cle, sym in GRANDS.items():
        etiquette(sym, t[cle], GRAND, pol, 11, 78).save(f"{dd}/{cle}.png")
    for cle, sym in PETITS.items():
        etiquette(sym, t[cle], PETIT, pol, 10, 58).save(f"{dd}/{sym}.png")
    # Fond avec la ligne d'aide dans la langue
    fond = Image.open(f"{OUT}/fond.png").convert("RGB")
    fond.paste((0, 0, 0), (0, 0, 6, 6))   # pixel (0,0) noir : rEFInd en tire la couleur d'écran du chargeur
    d = ImageDraw.Draw(fond)
    f = ImageFont.truetype(pol, 30)
    w = d.textlength(t["aide"], font=f)
    d.text(((fond.width - w) / 2, fond.height - 110), t["aide"], font=f, fill=(200, 204, 220))
    fond.save(f"{dd}/fond.png", optimize=True)
    for n in ("selection_big", "selection_small", "mouse"):
        if os.path.exists(f"{OUT}/{n}.png"):
            Image.open(f"{OUT}/{n}.png").save(f"{dd}/{n}.png")
    # Sélection à la taille des icônes étiquetées
    for nom, tt in (("selection_big", GRAND + 8), ("selection_small", PETIT + 8)):
        im = Image.new("RGBA", (tt, tt), (0, 0, 0, 0))
        ImageDraw.Draw(im).rounded_rectangle([0, 0, tt - 1, tt - 1], radius=tt // 6, fill=(255, 255, 255, 60))
        im.save(f"{dd}/{nom}.png")
print("icônes OK")
