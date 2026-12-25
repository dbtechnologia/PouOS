"""Criar: geração de imagens a partir de uma descrição em texto.

Dois motores:

1. **Local procedural** (sempre disponível, offline): interpreta palavras-chave
   da descrição (cenário, hora do dia, clima, cores, elementos) e compõe uma
   cena — paisagem, céu, água, montanhas, árvores, estrelas, formas abstratas —
   depois aplica um estilo (ilustração, aquarela, esboço, pixel art, neon...).
2. **Stable Diffusion local** (opcional): se o usuário tiver um servidor
   compatível com a API do AUTOMATIC1111/Forge (``/sdapi/v1/txt2img``)
   rodando em sua máquina ou rede, o PixelLab envia a descrição para ele.
"""
import base64
import hashlib
import io
import json
import re
import unicodedata
import urllib.request

import numpy as np
from PIL import Image

from . import effects
from .imaging import make_rng, gaussian, gaussian_gray, pil_to_np, np_to_pil, luminance

STYLES = [
    ("illustration", "Ilustração"),
    ("animation", "Animação"),
    ("watercolor", "Aquarela"),
    ("sketch", "Esboço"),
    ("oil", "Pintura a óleo"),
    ("pixel", "Pixel art"),
    ("neon", "Neon"),
    ("photo", "Realista suave"),
]

# palavras-chave (pt e en) -> conceitos
KEYWORDS = {
    "sunset": ["por do sol", "entardecer", "crepusculo", "sunset", "dusk", "fim de tarde"],
    "sunrise": ["amanhecer", "nascer do sol", "aurora", "sunrise", "dawn", "manha"],
    "night": ["noite", "noturno", "lua", "night", "moon", "estrelas", "stars", "madrugada"],
    "day": ["dia", "ensolarado", "sol", "day", "sunny", "meio-dia"],
    "ocean": ["mar", "oceano", "praia", "ocean", "sea", "beach", "lago", "lake", "rio", "river", "agua", "water"],
    "mountain": ["montanha", "montanhas", "serra", "mountain", "mountains", "colina", "hills", "morro"],
    "forest": ["floresta", "mata", "bosque", "forest", "arvore", "arvores", "tree", "trees", "selva", "jungle", "cerrado"],
    "desert": ["deserto", "desert", "dunas", "dunes", "areia", "sand", "sertao"],
    "snow": ["neve", "inverno", "snow", "winter", "gelo", "ice"],
    "city": ["cidade", "city", "predios", "buildings", "urbano", "metropole", "skyline", "vila", "village"],
    "space": ["espaco", "galaxia", "space", "galaxy", "nebulosa", "nebula", "universo", "cosmos", "planeta", "planet"],
    "abstract": ["abstrato", "abstract", "formas", "shapes", "geometrico", "geometric", "padrao", "pattern"],
    "storm": ["tempestade", "storm", "chuva", "rain", "nublado", "cloudy", "raios"],
    "flowers": ["flores", "flor", "flowers", "flower", "jardim", "garden", "primavera", "spring", "campo"],
    "fire": ["fogo", "fire", "chamas", "flames", "vulcao", "volcano", "lava"],
    "autumn": ["outono", "autumn", "fall", "folhas"],
    "fantasy": ["magico", "magia", "fantasia", "fantasy", "encantado", "sonho", "dream"],
}

COLOR_WORDS = {
    "vermelho": (0.85, 0.15, 0.15), "red": (0.85, 0.15, 0.15),
    "azul": (0.15, 0.35, 0.85), "blue": (0.15, 0.35, 0.85),
    "verde": (0.2, 0.7, 0.3), "green": (0.2, 0.7, 0.3),
    "amarelo": (0.95, 0.85, 0.2), "yellow": (0.95, 0.85, 0.2), "dourado": (0.9, 0.7, 0.25), "gold": (0.9, 0.7, 0.25),
    "laranja": (0.95, 0.5, 0.15), "orange": (0.95, 0.5, 0.15),
    "roxo": (0.5, 0.2, 0.75), "purple": (0.5, 0.2, 0.75), "violeta": (0.55, 0.3, 0.85),
    "rosa": (0.95, 0.45, 0.65), "pink": (0.95, 0.45, 0.65),
    "turquesa": (0.2, 0.8, 0.8), "ciano": (0.2, 0.8, 0.9), "cyan": (0.2, 0.8, 0.9),
    "preto": (0.05, 0.05, 0.07), "black": (0.05, 0.05, 0.07),
    "branco": (0.96, 0.96, 0.96), "white": (0.96, 0.96, 0.96),
    "cinza": (0.5, 0.5, 0.52), "gray": (0.5, 0.5, 0.52), "grey": (0.5, 0.5, 0.52),
    "marrom": (0.45, 0.28, 0.15), "brown": (0.45, 0.28, 0.15),
}


def _norm(text):
    t = unicodedata.normalize("NFD", text.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9\- ]+", " ", t)


def analyze_prompt(prompt):
    t = " " + _norm(prompt) + " "
    concepts = set()
    for c, words in KEYWORDS.items():
        for w in words:
            if (" " + w + " ") in t:
                concepts.add(c)
                break
    colors = [COLOR_WORDS[w] for w in t.split() if w in COLOR_WORDS]
    return concepts, colors


def _seed(prompt, variation):
    h = hashlib.sha256((prompt.strip().lower() + "#" + str(variation)).encode("utf-8")).hexdigest()
    return int(h[:12], 16)


def _fbm(rng, w, h, octaves=5, base=4):
    """Ruído fractal (soma de ruído suavizado em várias escalas)."""
    out = np.zeros((h, w), np.float32)
    amp, total = 1.0, 0.0
    for o in range(octaves):
        n = base * (2 ** o)
        g = rng.random((n + 1, n + 1)).astype(np.float32)
        im = Image.fromarray((g * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
        out += np.asarray(im, np.float32) / 255.0 * amp
        total += amp
        amp *= 0.5
    return out / total


def _ridge(rng, w, base_y, height, rough=1.0, octaves=6):
    x = np.zeros(w, np.float32)
    amp = height
    for o in range(octaves):
        n = 3 * (2 ** o)
        pts = rng.random(n + 1).astype(np.float32)
        x += np.interp(np.linspace(0, n, w), np.arange(n + 1), pts) * amp
        amp *= 0.5 * rough
    return base_y - x


def _mix(a, b, t):
    return np.asarray(a, np.float32) * (1 - t) + np.asarray(b, np.float32) * t


def _sky_palette(concepts, rng):
    if "space" in concepts:
        return (0.02, 0.01, 0.06), (0.10, 0.04, 0.20)
    if "night" in concepts:
        return (0.02, 0.03, 0.10), (0.10, 0.14, 0.32)
    if "sunset" in concepts or "fire" in concepts:
        return (0.25, 0.12, 0.40), (0.99, 0.55, 0.25)
    if "sunrise" in concepts:
        return (0.35, 0.50, 0.85), (1.0, 0.78, 0.55)
    if "storm" in concepts:
        return (0.20, 0.22, 0.27), (0.48, 0.50, 0.55)
    if "snow" in concepts:
        return (0.55, 0.68, 0.85), (0.90, 0.93, 0.98)
    if "desert" in concepts:
        return (0.30, 0.55, 0.90), (0.95, 0.85, 0.65)
    if "fantasy" in concepts:
        return (0.30, 0.15, 0.55), (0.95, 0.60, 0.85)
    return (0.22, 0.48, 0.88), (0.70, 0.86, 0.98)


def _paint(canvas, mask, color, alpha=1.0):
    m = (np.clip(mask, 0, 1) * alpha)[..., None]
    canvas[...] = canvas * (1 - m) + np.asarray(color, np.float32) * m


def compose_scene(prompt, w=768, h=512, variation=0):
    rng = make_rng(_seed(prompt, variation))
    concepts, colors = analyze_prompt(prompt)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    ny = yy / h
    nx = xx / w

    if "abstract" in concepts or (not concepts and colors):
        return _abstract(rng, w, h, colors)

    top, bottom = _sky_palette(concepts, rng)
    if colors:
        bottom = _mix(bottom, colors[0], 0.45)
        if len(colors) > 1:
            top = _mix(top, colors[1], 0.35)
    img = _mix(top, bottom, (ny ** 1.2)[..., None])
    horizon = 0.62 + rng.uniform(-0.06, 0.05)

    night = bool(concepts & {"night", "space"})
    # estrelas
    if night:
        n = int(w * h / 900)
        sx = rng.integers(0, w, n)
        sy = rng.integers(0, int(h * horizon), n)
        star = np.zeros((h, w), np.float32)
        star[sy, sx] = rng.random(n) ** 3 * 1.5
        star = np.maximum(star, gaussian_gray(star, 1.2) * 3)
        img = img + star[..., None] * 0.9
    if "space" in concepts:
        neb = _fbm(rng, w, h, 6, 3)
        c1 = colors[0] if colors else (0.6, 0.2, 0.8)
        c2 = colors[1] if len(colors) > 1 else (0.1, 0.6, 0.9)
        cloud = np.clip((neb - 0.45) * 3, 0, 1)
        img = img + (np.asarray(c1) * cloud[..., None] * 0.6 + np.asarray(c2) * (cloud ** 2)[..., None] * 0.5)
        # planeta
        r = rng.uniform(0.08, 0.16) * w
        cx, cy = rng.uniform(0.25, 0.75) * w, rng.uniform(0.3, 0.6) * h
        d = np.hypot(xx - cx, yy - cy)
        body = np.clip(r - d, 0, 1)
        shade = np.clip(((xx - cx) * -0.6 + (yy - cy) * -0.8) / r * 0.5 + 0.6, 0.1, 1)
        pc = colors[2] if len(colors) > 2 else (0.85, 0.55, 0.35)
        band = 0.85 + 0.15 * np.sin((yy - cy) / r * 9)
        planet = np.asarray(pc, np.float32)[None, None] * (shade * band)[..., None]
        m = body[..., None]
        img = img * (1 - m) + planet * m
        return _finish(np.clip(img, 0, 1))

    # sol ou lua
    sun_x = rng.uniform(0.25, 0.75) * w
    if "sunset" in concepts or "sunrise" in concepts:
        sun_y = horizon * h - rng.uniform(0.02, 0.12) * h
        sun_col = (1.0, 0.85, 0.55)
    elif night:
        sun_y = rng.uniform(0.12, 0.35) * h
        sun_col = (0.95, 0.95, 0.88)
    else:
        sun_y = rng.uniform(0.10, 0.30) * h
        sun_col = (1.0, 0.98, 0.88)
    if "storm" not in concepts:
        r = (0.05 if night else 0.06) * w
        d = np.hypot(xx - sun_x, yy - sun_y)
        _paint(img, np.clip(r - d, 0, 1), sun_col)
        halo = np.exp(-(d / (r * (4 if not night else 2.5))) ** 2)
        img = img + np.asarray(sun_col) * halo[..., None] * (0.35 if not night else 0.18)

    # nuvens
    cl = _fbm(rng, w, h, 5, 3)
    cover = 0.55 if "storm" in concepts else (0.68 if night else 0.62)
    clouds = np.clip((cl - cover) * 4, 0, 1) * np.clip((horizon - ny) * 3, 0, 1)
    ccol = (0.35, 0.36, 0.40) if "storm" in concepts else _mix(bottom, (1, 1, 1), 0.6)
    _paint(img, clouds, ccol, 0.85)

    # montanhas
    if "mountain" in concepts or "snow" in concepts or not (concepts & {"ocean", "desert", "city"}):
        layers = 3
        for i in range(layers):
            depth = (i + 1) / (layers + 1)
            ridge = _ridge(rng, w, horizon * h + i * 0.04 * h, (0.28 - i * 0.06) * h, 1.0)
            mask = (yy > ridge[None, :]).astype(np.float32)
            shade = _mix(top, (0.04, 0.05, 0.08), 0.55 if not night else 0.8)
            far = _mix(bottom, shade, 0.30 + depth * 0.6)
            far = _mix(far, (0.35, 0.42, 0.38), 0.15) if not night and "sunset" not in concepts else far
            if "desert" in concepts:
                far = _mix(far, (0.75, 0.5, 0.3), 0.5)
            _paint(img, mask, far)
            if "snow" in concepts and i == 0:
                cap = mask * (yy < ridge[None, :] + 0.05 * h) * (ridge[None, :] < horizon * h - 0.08 * h)
                _paint(img, cap, (0.95, 0.96, 1.0), 0.9)

    # terreno / água
    ground_y = horizon * h + 0.06 * h
    if "ocean" in concepts:
        water_m = (yy > horizon * h).astype(np.float32)
        wc = _mix(top, (0.05, 0.2, 0.35), 0.5)
        waves = 0.5 + 0.5 * np.sin(xx / w * 60 + rng.random() * 6 + (yy / h) ** 2 * 140)
        water = _mix(wc, bottom, ((1 - (ny - horizon) / (1 - horizon)) * 0.5)[..., None])
        water = water + (waves * 0.05)[..., None]
        # reflexo do sol
        refl = np.exp(-((xx - sun_x) / (0.05 * w)) ** 2) * water_m * (0.5 + 0.5 * waves)
        water = water + np.asarray(sun_col) * refl[..., None] * (0.4 if "storm" not in concepts else 0.05)
        img = img * (1 - water_m[..., None]) + water * water_m[..., None]
        if "forest" not in concepts and "city" not in concepts:
            return _finish(np.clip(img, 0, 1))
        ground_y = h * 0.9
    gcol = (0.25, 0.45, 0.2)
    if "desert" in concepts:
        gcol = (0.85, 0.65, 0.4)
    elif "snow" in concepts:
        gcol = (0.92, 0.94, 0.98)
    elif "autumn" in concepts:
        gcol = (0.55, 0.35, 0.15)
    if night:
        gcol = _mix(gcol, (0.02, 0.03, 0.06), 0.7)
    elif "sunset" in concepts:
        gcol = _mix(gcol, (0.3, 0.1, 0.15), 0.4)
    hill = _ridge(rng, w, ground_y + 0.08 * h, 0.08 * h, 0.6, 4)
    gm = (yy > hill[None, :]).astype(np.float32)
    tex = _fbm(rng, w, h, 4, 8)
    ground = np.asarray(gcol, np.float32)[None, None] * (0.85 + 0.3 * tex)[..., None]
    if "desert" in concepts:
        ground = ground * (0.9 + 0.1 * np.sin(xx / w * 25 + yy / h * 40))[..., None]
    img = img * (1 - gm[..., None]) + ground * gm[..., None]

    if "city" in concepts:
        x = 0
        while x < w:
            bw = int(rng.uniform(0.04, 0.09) * w)
            bh = rng.uniform(0.12, 0.38) * h
            top_y = hill.min() - bh
            m = ((xx >= x) & (xx < x + bw) & (yy > top_y) & (yy < hill[None, :] + 2)).astype(np.float32)
            bc = (0.06, 0.07, 0.12) if night else _mix(bottom, (0.25, 0.27, 0.32), 0.6)
            _paint(img, m, bc)
            # janelas
            win = m * ((xx - x) % 9 < 4) * ((yy - top_y) % 12 < 6) * (rng.random((h, w)) < (0.55 if night else 0.25))
            _paint(img, win, (1.0, 0.85, 0.45) if night else (0.75, 0.85, 0.95), 0.9)
            x += bw + int(rng.uniform(0, 0.015) * w)

    if "forest" in concepts or "autumn" in concepts or ("flowers" not in concepts and "desert" not in concepts and "snow" not in concepts and "city" not in concepts and rng.random() < 0.5):
        n = int(rng.uniform(10, 26))
        for _ in range(n):
            tx = rng.uniform(0, w)
            base = np.interp(tx, np.arange(w), hill) + rng.uniform(0, 0.06) * h
            th = rng.uniform(0.10, 0.22) * h * (base / h)
            tw = th * rng.uniform(0.35, 0.5)
            tri = (yy < base) & (yy > base - th) & (np.abs(xx - tx) < (yy - (base - th)) / th * tw / 2)
            leaf = (0.08, 0.3, 0.12)
            if "autumn" in concepts:
                leaf = [(0.8, 0.35, 0.1), (0.85, 0.6, 0.15), (0.6, 0.2, 0.1)][int(rng.integers(0, 3))]
            if "snow" in concepts:
                leaf = (0.15, 0.3, 0.25)
            if night:
                leaf = _mix(leaf, (0.01, 0.02, 0.04), 0.7)
            _paint(img, tri.astype(np.float32), leaf)
            trunk = (np.abs(xx - tx) < tw * 0.08) & (yy >= base - th * 0.1) & (yy < base + th * 0.08)
            _paint(img, trunk.astype(np.float32), (0.25, 0.15, 0.08) if not night else (0.03, 0.02, 0.02))

    if "flowers" in concepts:
        n = int(w * h / 1200)
        fx = rng.uniform(0, w, n)
        fy = rng.uniform(ground_y + 0.05 * h, h, n)
        pal = colors or [(0.95, 0.3, 0.4), (1.0, 0.85, 0.2), (0.9, 0.5, 0.9), (1, 1, 1)]
        flowers = np.zeros((h, w, 3), np.float32)
        fm = np.zeros((h, w), np.float32)
        for i in range(n):
            x, y = int(fx[i]), int(fy[i])
            r = int(1 + (y / h) ** 2 * 6)
            y0, y1, x0, x1 = max(0, y - r), min(h, y + r + 1), max(0, x - r), min(w, x + r + 1)
            flowers[y0:y1, x0:x1] = pal[i % len(pal)]
            fm[y0:y1, x0:x1] = 1
        fm = gaussian_gray(fm, 0.8)
        img = img * (1 - fm[..., None]) + flowers * fm[..., None]

    if "fire" in concepts:
        fl = _fbm(rng, w, h, 5, 6)
        flame = np.clip((ny - 0.55) * 2.5 + (fl - 0.5) * 1.6, 0, 1) ** 2
        img = img + np.stack([flame, flame * 0.45, flame * 0.08], -1)

    if "storm" in concepts:
        rain = (rng.random((h, w)) < 0.02).astype(np.float32)
        from .effects import blur_motion
        rr = blur_motion(np.repeat(rain[..., None], 4, 2), 15, 75)[..., 0]
        img = img + rr[..., None] * 1.5

    if "fantasy" in concepts:
        n = 80
        glow = np.zeros((h, w), np.float32)
        glow[rng.integers(0, h, n), rng.integers(0, w, n)] = 1
        glow = gaussian_gray(glow, 3) * 30
        img = img + glow[..., None] * np.array([1.0, 0.85, 0.5])

    # neblina atmosférica no horizonte
    fog = np.exp(-((ny - horizon) / 0.12) ** 2) * (0.25 if not night else 0.1)
    img = img * (1 - fog[..., None]) + np.asarray(bottom) * fog[..., None]
    return _finish(np.clip(img, 0, 1))


def _abstract(rng, w, h, colors):
    pal = colors or [tuple(rng.random(3)) for _ in range(4)]
    while len(pal) < 4:
        pal.append(tuple(np.clip(np.asarray(pal[-1]) * rng.uniform(0.6, 1.3) + rng.uniform(-0.2, 0.2, 3), 0, 1)))
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    img = _mix(pal[0], pal[1], (xx / w * 0.6 + yy / h * 0.4)[..., None])
    for i in range(int(rng.integers(6, 14))):
        cx, cy = rng.uniform(0, w), rng.uniform(0, h)
        r = rng.uniform(0.05, 0.3) * min(w, h)
        kind = rng.integers(0, 3)
        if kind == 0:
            m = np.clip(r - np.hypot(xx - cx, yy - cy), 0, 1)
        elif kind == 1:
            m = ((np.abs(xx - cx) < r) & (np.abs(yy - cy) < r * 0.6)).astype(np.float32)
        else:
            m = np.clip(r * 0.12 - np.abs(np.hypot(xx - cx, yy - cy) - r), 0, 1)
        _paint(img, m, pal[(i % (len(pal) - 1)) + 1], rng.uniform(0.5, 0.95))
    n = _fbm(rng, w, h, 4, 3)
    img = img * (0.9 + 0.2 * n[..., None])
    return _finish(np.clip(img, 0, 1))


def _finish(rgb):
    a = np.ones(rgb.shape[:2] + (1,), np.float32)
    return np.concatenate([rgb.astype(np.float32), a], 2)


def stylize(arr, style):
    if style == "illustration":
        out = effects.posterize(gaussian(arr, 1.0), 9)
        e = effects.edges(arr)[..., :3].mean(2)
        line = np.clip(1 - e * 1.3, 0.25, 1)[..., None]
        out[..., :3] = out[..., :3] * line
        return out
    if style == "animation":
        return effects.cartoon(arr)
    if style == "watercolor":
        return effects.watercolor(arr)
    if style == "sketch":
        return effects.sketch(arr, 0.8)
    if style == "oil":
        return effects.oil_paint(arr, 7)
    if style == "pixel":
        h, w = arr.shape[:2]
        im = np_to_pil(arr).convert("RGB")
        small = im.resize((max(1, w // 8), max(1, h // 8)), Image.BILINEAR)
        small = small.quantize(24).convert("RGB")
        return pil_to_np(small.resize((w, h), Image.NEAREST))
    if style == "neon":
        return effects.neon(effects.glow(arr, 8, 50))
    if style == "photo":
        return effects.glow(gaussian(arr, 0.6), 12, 25)
    return arr


def generate_local(prompt, style="illustration", size=(768, 512), variation=0):
    w, h = size
    scene = compose_scene(prompt, w, h, variation)
    return stylize(scene, style)


# ----------------------------------------------------------- Stable Diffusion
STYLE_PROMPTS = {
    "illustration": "digital illustration, clean lines, vibrant",
    "animation": "3d animation style, soft lighting, cute",
    "watercolor": "watercolor painting, soft washes, paper texture",
    "sketch": "pencil sketch, graphite, hand drawn",
    "oil": "oil painting, thick brush strokes",
    "pixel": "pixel art, 16-bit",
    "neon": "neon lights, synthwave, glowing",
    "photo": "photograph, natural light, detailed",
}


def generate_sd(url, prompt, style="illustration", size=(768, 512), variation=0, steps=25,
                negative="blurry, low quality, watermark, text", init_image=None, timeout=300):
    """Envia a descrição a um servidor compatível com a API do AUTOMATIC1111."""
    w, h = size
    payload = {
        "prompt": prompt + ", " + STYLE_PROMPTS.get(style, ""),
        "negative_prompt": negative,
        "width": int(w) // 8 * 8, "height": int(h) // 8 * 8,
        "steps": int(steps), "seed": _seed(prompt, variation) % (2 ** 31), "cfg_scale": 7,
    }
    endpoint = "/sdapi/v1/txt2img"
    if init_image is not None:
        buf = io.BytesIO()
        np_to_pil(init_image).convert("RGB").save(buf, "PNG")
        payload["init_images"] = [base64.b64encode(buf.getvalue()).decode("ascii")]
        payload["denoising_strength"] = 0.6
        endpoint = "/sdapi/v1/img2img"
    req = urllib.request.Request(url.rstrip("/") + endpoint, data=json.dumps(payload).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode("utf-8"))
    raw = base64.b64decode(data["images"][0].split(",", 1)[-1])
    return pil_to_np(Image.open(io.BytesIO(raw)))


def generate_openai(url, api_key, model, prompt, size=(768, 512), variation=0, timeout=300):
    """Servidor compatível com a API de imagens da OpenAI (LocalAI offline, ou um serviço online)."""
    w, h = size
    base = url.rstrip("/")
    endpoint = base + ("/images/generations" if base.endswith("/v1") else "/v1/images/generations")
    payload = {"prompt": prompt, "model": model or "stablediffusion", "n": 1,
               "size": "%dx%d" % (int(w) // 8 * 8, int(h) // 8 * 8), "response_format": "b64_json"}
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = "Bearer " + api_key
    req = urllib.request.Request(endpoint, data=json.dumps(payload).encode("utf-8"), headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode("utf-8"))
    item = data["data"][0]
    if item.get("b64_json"):
        raw = base64.b64decode(item["b64_json"])
    else:
        with urllib.request.urlopen(item["url"], timeout=timeout) as r2:
            raw = r2.read()
    return pil_to_np(Image.open(io.BytesIO(raw)))


def check_sd(url, timeout=4):
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/sdapi/v1/sd-models", timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


SUGGESTIONS = [
    "pôr do sol nas montanhas com floresta",
    "noite estrelada sobre o mar com lua",
    "cidade à noite com prédios iluminados",
    "deserto com dunas ao entardecer",
    "galáxia roxa e azul com planeta",
    "campo de flores na primavera",
    "montanhas com neve ao amanhecer",
    "formas abstratas laranja e azul",
    "floresta de outono encantada",
    "tempestade sobre o oceano",
]
