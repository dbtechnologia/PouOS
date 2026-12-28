#!/usr/bin/env python3
"""Génère les images d'animation de démarrage (piolho + anneau tournant) pour le chargeur."""
import math, sys
from PIL import Image, ImageDraw
SORTIE = sys.argv[1] if len(sys.argv) > 1 else "overlay/common/boot/images"
LOGO = Image.open(f"{SORTIE}/pouos-logo.png").convert("RGBA")
N, T = 12, 240
for k in range(N):
    S = 4
    im = Image.new("RGBA", (T * S, T * S), (0, 0, 0, 255))
    d = ImageDraw.Draw(im)
    for i in range(N):
        a = 2 * math.pi * i / N - math.pi / 2
        age = (k - i) % N
        v = int(255 * max(0.12, 1 - age / (N * 0.75)))
        r = T * S * 0.45; cx = T * S / 2 + r * math.cos(a); cy = T * S / 2 + r * math.sin(a)
        rr = T * S * 0.028
        d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=(v, v, v, 255))
    im = im.resize((T, T), Image.LANCZOS)
    lg = LOGO.resize((int(LOGO.width * 0.62), int(LOGO.height * 0.62)), Image.LANCZOS)
    im.alpha_composite(lg, ((T - lg.width) // 2, (T - lg.height) // 2))
    im.convert("RGB").save(f"{SORTIE}/pouos-anim-{k + 1:02d}.png", optimize=True)
