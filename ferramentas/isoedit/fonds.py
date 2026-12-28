#!/usr/bin/env python3
"""Génère les 60 fonds d'écran originaux de pouOS (50 fixes + 10 dynamiques).

Usage : fonds.py dossier_wallpapers dossier_dynamiques

  dossier_wallpapers/pouOS-<nom>/        paquet Plasma (metadata.json + contents/images)
  dossier_dynamiques/<nom>/aube|jour|crepuscule|nuit.jpg
      fonds dynamiques : l'image suit l'heure du jour (pou-apparence --dynamique)

Tout est calculé (dégradés, reliefs, ondes, aurores, lumière) : aucune image
extérieure, donc aucun problème de droits.
"""
import json, math, os, sys
import numpy as np
from PIL import Image, ImageFilter

W, H = 2560, 1440
OUT, DYN = sys.argv[1], sys.argv[2]
rng = np.random.default_rng(7)
Y, X = np.mgrid[0:H, 0:W].astype(np.float32)
U, V = X / W, Y / H


def hexrgb(h):
    h = h.lstrip("#"); return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32)


def degrade(c1, c2, angle=90):
    a = math.radians(angle)
    t = (U * math.cos(a) + V * math.sin(a))
    t = (t - t.min()) / (t.max() - t.min())
    return hexrgb(c1) * (1 - t[..., None]) + hexrgb(c2) * t[..., None]


def tache(img, cx, cy, r, couleur, force=0.85):
    d = np.sqrt((U - cx) ** 2 * (W / H) ** 2 + (V - cy) ** 2)
    m = np.clip(1 - d / r, 0, 1) ** 2 * force
    return img * (1 - m[..., None]) + hexrgb(couleur) * m[..., None]


def grain(img, f=3.0):
    return img + rng.normal(0, f, img.shape[:2])[..., None]


def finir(img, flou=0):
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    if flou:
        im = im.filter(ImageFilter.GaussianBlur(flou))
    return im


# --- Styles -------------------------------------------------------------------
def maille(p):          # dégradé maillé doux (style macOS récent)
    img = degrade(p[0], p[1], p[4])
    for i, (cx, cy, r) in enumerate(((0.15, 0.2, 0.7), (0.85, 0.75, 0.8), (0.6, 0.1, 0.5))):
        img = tache(img, cx, cy, r, p[2 + i % 2])
    return grain(np.asarray(finir(img, 40), np.float32), 2.0)


def dunes(p):           # couches de collines / dunes
    img = degrade(p[0], p[1], 90)
    for k in range(5):
        base = 0.45 + k * 0.12
        crete = base + 0.05 * np.sin(U * (3 + k) * math.pi + k * 1.7) + 0.025 * np.sin(U * 11 * math.pi + k)
        t = k / 4
        col = hexrgb(p[2]) * (1 - t) + hexrgb(p[3]) * t
        masque = (V > crete).astype(np.float32)
        ombre = np.clip((V - crete) * 6, 0, 1)[..., None] * 0.25
        img = img * (1 - masque[..., None]) + (col * (1 - ombre)) * masque[..., None]
    return grain(np.asarray(finir(img, 1.5), np.float32), 2.5)


def ondes(p):           # rubans ondulés lumineux
    img = degrade(p[0], p[1], 120)
    for k in range(7):
        c = 0.3 + k * 0.07 + 0.08 * np.sin(U * 2.2 * math.pi + k * 0.6)
        d = np.abs(V - c)
        m = np.exp(-(d / (0.012 + 0.004 * k)) ** 2) * 0.55
        img = img * (1 - m[..., None]) + hexrgb(p[2 + k % 2]) * m[..., None]
    return grain(np.asarray(finir(img, 3), np.float32), 2.0)


def aurore(p):          # aurore boréale au-dessus d'un horizon
    img = degrade(p[0], p[1], 90)
    for k in range(4):
        c = 0.35 + 0.08 * np.sin(U * (1.5 + k * 0.4) * math.pi + k)
        m = np.clip(1 - np.abs(V - c) / (0.10 + 0.03 * k), 0, 1) ** 3 * (0.55 + 0.25 * np.sin(U * 25 + k)) ** 2
        img = img + hexrgb(p[2 + k % 2]) * m[..., None] * 0.9
    etoiles = (rng.random((H, W)) > 0.9993).astype(np.float32) * 220 * (V < 0.6)
    img = img + etoiles[..., None]
    sol = (V > 0.82 + 0.02 * np.sin(U * 9)).astype(np.float32)
    img = img * (1 - sol[..., None]) + hexrgb("#0b0d14") * sol[..., None]
    return np.asarray(finir(img, 1.2), np.float32)


def bokeh(p):           # lumières floues
    img = degrade(p[0], p[1], 60)
    for _ in range(45):
        cx, cy, r = rng.random(), rng.random(), 0.02 + rng.random() * 0.09
        img = tache(img, cx, cy, r, p[2 + int(rng.random() * 2)], 0.35 + rng.random() * 0.3)
    return grain(np.asarray(finir(img, 6), np.float32), 1.5)


def verre(p):           # formes de verre superposées (style iOS)
    img = degrade(p[0], p[1], 135)
    for k in range(6):
        cx, cy = 0.2 + 0.6 * rng.random(), 0.2 + 0.6 * rng.random()
        ang = rng.random() * math.pi
        xr = (U - cx) * math.cos(ang) + (V - cy) * math.sin(ang)
        yr = -(U - cx) * math.sin(ang) + (V - cy) * math.cos(ang)
        m = ((xr / 0.28) ** 2 + (yr / 0.16) ** 2 < 1).astype(np.float32) * 0.28
        img = img * (1 - m[..., None]) + hexrgb(p[2 + k % 2]) * m[..., None]
    return grain(np.asarray(finir(img, 18), np.float32), 1.5)


STYLES = [maille, dunes, ondes, aurore, bokeh, verre]
PALETTES = [
    ("Indigo", ["#1c1f4a", "#5a64d8", "#9ea7ff", "#e07ad8", 110]), ("Corail", ["#ff9a8b", "#ff6a88", "#ffd3a5", "#ff99ac", 45]),
    ("Lagon", ["#0f4c5c", "#26c6da", "#a7ffeb", "#00838f", 100]), ("Prairie", ["#134e5e", "#71b280", "#d4fc79", "#96e6a1", 80]),
    ("Sable", ["#c79081", "#dfa579", "#f6d365", "#fda085", 70]), ("Minuit", ["#0f2027", "#203a43", "#2c5364", "#4ca1af", 90]),
    ("Lavande", ["#a18cd1", "#fbc2eb", "#e0c3fc", "#8ec5fc", 120]), ("Braise", ["#200122", "#6f0000", "#ff512f", "#f09819", 95]),
    ("Glacier", ["#e0eafc", "#cfdef3", "#a1c4fd", "#c2e9fb", 110]), ("Forêt", ["#0b3d2e", "#1e6f50", "#a8e063", "#56ab2f", 85]),
]
VARIANTES = ["Brume", "Relief", "Ruban", "Aurore", "Lumière", "Verre"]
os.makedirs(OUT, exist_ok=True); os.makedirs(DYN, exist_ok=True)

n = 0
for i, (pnom, pal) in enumerate(PALETTES):
    for j in range(5):                       # 10 palettes x 5 styles = 50 fonds fixes
        style = STYLES[(i + j) % len(STYLES)]
        nom = f"{pnom} {VARIANTES[(i + j) % len(VARIANTES)]}"
        slug = "pouOS-" + "".join(c for c in nom.replace(" ", "-") if c.isalnum() or c == "-").replace("ê", "e")
        d = os.path.join(OUT, slug, "contents", "images"); os.makedirs(d, exist_ok=True)
        img = finir(style(pal))
        img.save(os.path.join(d, f"{W}x{H}.jpg"), quality=88, optimize=True, progressive=True)
        img.resize((400, 225), Image.LANCZOS).save(os.path.join(OUT, slug, "contents", "screenshot.jpg"), quality=85)
        json.dump({"KPlugin": {"Id": slug, "Name": nom, "Authors": [{"Name": "Projet pouOS"}], "License": "CC0-1.0"}},
                  open(os.path.join(OUT, slug, "metadata.json"), "w"), ensure_ascii=False, indent=1)
        n += 1

# --- 10 fonds dynamiques : un paysage, quatre moments de la journée ----------
MOMENTS = {  # ciel haut, ciel bas, soleil/lune (x, y, couleur), teinte du relief, luminosité
    "aube":       ("#2b3a67", "#f6a98b", (0.25, 0.62, "#ffd6a5"), 0.55),
    "jour":       ("#3f8ce0", "#bfe3ff", (0.62, 0.18, "#fff7d6"), 1.0),
    "crepuscule": ("#3b1d4a", "#ff7e5f", (0.78, 0.60, "#ffb36b"), 0.5),
    "nuit":       ("#05070f", "#16213e", (0.70, 0.20, "#e8ecff"), 0.22),
}
PAYSAGES = [
    ("Montagnes", ["#3d4f5c", "#2b3640", "#1c242b"]), ("Littoral", ["#2f6f73", "#1f4d52", "#14363a"]),
    ("Désert", ["#c98b5a", "#a86a43", "#7a4a2d"]), ("Collines", ["#4f7a4a", "#3a5e37", "#264126"]),
    ("Volcan", ["#4a3b3b", "#352a2a", "#221a1a"]), ("Lac", ["#365a73", "#28465a", "#1a3040"]),
    ("Toundra", ["#8a9aa8", "#6d7d8a", "#4f5c66"]), ("Canyon", ["#b55d3c", "#8f452b", "#66301d"]),
    ("Archipel", ["#2e7d6b", "#215c4f", "#173f37"]), ("Plateau", ["#6b5b7a", "#53465f", "#3b3245"]),
]
for k, (pnom, reliefs) in enumerate(PAYSAGES):
    d = os.path.join(DYN, pnom.replace("é", "e")); os.makedirs(d, exist_ok=True)
    for moment, (haut, bas, (sx, sy, sc), lum) in MOMENTS.items():
        img = degrade(haut, bas, 90)
        img = tache(img, sx, sy, 0.10, sc, 0.95)
        img = tache(img, sx, sy, 0.45, sc, 0.25)
        if moment == "nuit":
            img = img + ((rng.random((H, W)) > 0.9992) * 200 * (V < 0.55)).astype(np.float32)[..., None]
        for c, col in enumerate(reliefs):
            base = 0.55 + c * 0.11
            crete = base + 0.07 * np.sin(U * (2 + c + k * 0.3) * math.pi + k + c) + 0.03 * np.sin(U * (13 + k) * math.pi + c)
            if pnom in ("Littoral", "Lac", "Archipel") and c == 2:
                crete = np.full_like(U, 0.86)           # eau
            m = (V > crete).astype(np.float32)
            colr = hexrgb(col) * lum + hexrgb(bas) * 0.12 * (1 - c / 3)
            img = img * (1 - m[..., None]) + colr * m[..., None]
        img = finir(grain(np.asarray(finir(img, 1.2), np.float32), 2.0))
        img.save(os.path.join(d, f"{moment}.jpg"), quality=88, optimize=True, progressive=True)
    # Paquet Plasma (image du jour) pour le sélecteur standard de KDE
    slug = "pouOS-Dynamique-" + pnom.replace("é", "e")
    dd = os.path.join(OUT, slug, "contents", "images"); os.makedirs(dd, exist_ok=True)
    jour = Image.open(os.path.join(d, "jour.jpg")); jour.save(os.path.join(dd, f"{W}x{H}.jpg"), quality=88)
    jour.resize((400, 225), Image.LANCZOS).save(os.path.join(OUT, slug, "contents", "screenshot.jpg"), quality=85)
    json.dump({"KPlugin": {"Id": slug, "Name": f"{pnom} (dynamique)", "Authors": [{"Name": "Projet pouOS"}],
               "License": "CC0-1.0"}, "X-pouOS-Dynamique": pnom.replace("é", "e")},
              open(os.path.join(OUT, slug, "metadata.json"), "w"), ensure_ascii=False, indent=1)
    n += 1
print(f"{n} fonds")
