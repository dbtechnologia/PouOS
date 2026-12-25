"""Motor de ajustes não destrutivos (luz, cor, detalhe, efeitos, curvas, HSL).

Os ajustes são descritos por um dicionário simples (serializável em JSON),
o que permite copiar/colar ajustes, salvar predefinições e editar em lote.
"""
import copy
import numpy as np

from .imaging import (make_rng, gaussian, gaussian_gray, luminance, rgb_to_hsv,
                      hsv_to_rgb)

# (chave, rótulo, mínimo, máximo, padrão, seção)
SLIDERS = [
    ("exposure", "Exposição", -3.0, 3.0, 0.0, "Luz"),
    ("brightness", "Brilho", -100, 100, 0, "Luz"),
    ("contrast", "Contraste", -100, 100, 0, "Luz"),
    ("highlights", "Realces", -100, 100, 0, "Luz"),
    ("shadows", "Sombras", -100, 100, 0, "Luz"),
    ("whites", "Brancos", -100, 100, 0, "Luz"),
    ("blacks", "Pretos", -100, 100, 0, "Luz"),
    ("temperature", "Temperatura", -100, 100, 0, "Cor"),
    ("tint", "Matiz (verde/magenta)", -100, 100, 0, "Cor"),
    ("saturation", "Saturação", -100, 100, 0, "Cor"),
    ("vibrance", "Vivacidade", -100, 100, 0, "Cor"),
    ("hue", "Girar cores", -180, 180, 0, "Cor"),
    ("clarity", "Nitidez local (clareza)", -100, 100, 0, "Detalhe"),
    ("dehaze", "Remover névoa", 0, 100, 0, "Detalhe"),
    ("sharpen", "Nitidez", 0, 100, 0, "Detalhe"),
    ("denoise", "Redução de ruído", 0, 100, 0, "Detalhe"),
    ("vignette", "Vinheta", -100, 100, 0, "Efeitos"),
    ("grain", "Granulação", 0, 100, 0, "Efeitos"),
    ("fade", "Desbotar", 0, 100, 0, "Efeitos"),
    ("bw", "Preto e branco", 0, 100, 0, "Efeitos"),
    ("sepia", "Sépia", 0, 100, 0, "Efeitos"),
    ("levels_black", "Níveis: entrada preta", 0, 100, 0, "Níveis"),
    ("levels_white", "Níveis: entrada branca", 0, 100, 100, "Níveis"),
    ("levels_gamma", "Níveis: gama", 0.2, 3.0, 1.0, "Níveis"),
]

HSL_COLORS = [
    ("red", "Vermelhos", 0.0), ("orange", "Laranjas", 30 / 360.0),
    ("yellow", "Amarelos", 60 / 360.0), ("green", "Verdes", 120 / 360.0),
    ("cyan", "Cianos", 180 / 360.0), ("blue", "Azuis", 230 / 360.0),
    ("purple", "Roxos", 275 / 360.0), ("magenta", "Magentas", 320 / 360.0),
]

SECTIONS = ["Luz", "Cor", "Detalhe", "Efeitos", "Níveis"]


def default_params():
    p = {k: d for (k, _l, _a, _b, d, _s) in SLIDERS}
    p["curve"] = [[0.0, 0.0], [1.0, 1.0]]
    p["hsl"] = {c: [0, 0, 0] for (c, _l, _h) in HSL_COLORS}  # matiz, saturação, luminância
    p["rotate"] = 0.0
    p["rot90"] = 0  # quartos de volta no sentido horário
    p["flip_h"] = False
    p["flip_v"] = False
    p["crop"] = None  # [x0, y0, x1, y1] relativos 0..1
    return p


def is_default(params):
    return normalize(params) == default_params()


def normalize(params):
    p = default_params()
    if params:
        for k, v in params.items():
            if k in p:
                p[k] = copy.deepcopy(v)
    return p


def _curve_lut(points, n=1024):
    pts = sorted([(float(x), float(y)) for x, y in points])
    xs = np.array([p[0] for p in pts])
    ys = np.array([p[1] for p in pts])
    grid = np.linspace(0, 1, n)
    if len(pts) >= 3:
        # interpolação monotônica (Fritsch–Carlson) para curvas suaves
        d = np.diff(ys) / np.maximum(np.diff(xs), 1e-6)
        m = np.zeros_like(ys)
        m[1:-1] = np.where(d[:-1] * d[1:] > 0, (d[:-1] + d[1:]) / 2, 0)
        m[0], m[-1] = d[0], d[-1]
        idx = np.clip(np.searchsorted(xs, grid) - 1, 0, len(xs) - 2)
        h = np.maximum(xs[idx + 1] - xs[idx], 1e-6)
        t = (grid - xs[idx]) / h
        h00 = 2 * t ** 3 - 3 * t ** 2 + 1
        h10 = t ** 3 - 2 * t ** 2 + t
        h01 = -2 * t ** 3 + 3 * t ** 2
        h11 = t ** 3 - t ** 2
        out = h00 * ys[idx] + h10 * h * m[idx] + h01 * ys[idx + 1] + h11 * h * m[idx + 1]
    else:
        out = np.interp(grid, xs, ys)
    return np.clip(out, 0, 1).astype(np.float32)


def _apply_lut(x, lut):
    n = len(lut) - 1
    return lut[np.clip((x * n).astype(np.int32), 0, n)]


def geometry(arr, p):
    """Corte, rotação e espelhamento."""
    from .imaging import np_to_pil, pil_to_np
    from PIL import Image
    out = arr
    k = int(p.get("rot90") or 0) % 4
    if k:
        out = np.rot90(out, -k)
    if p.get("flip_h"):
        out = out[:, ::-1]
    if p.get("flip_v"):
        out = out[::-1]
    rot = float(p.get("rotate") or 0)
    if abs(rot) > 0.01:
        im = np_to_pil(out)
        w, h = im.size
        im = im.rotate(-rot, Image.BICUBIC, expand=False)
        # recorta para remover cantos vazios
        a = abs(np.radians(rot))
        k = 1.0 / (np.cos(a) + max(w, h) / float(min(w, h)) * np.sin(a))
        nw, nh = int(w * k), int(h * k)
        x0, y0 = (w - nw) // 2, (h - nh) // 2
        im = im.crop((x0, y0, x0 + nw, y0 + nh))
        out = pil_to_np(im)
    c = p.get("crop")
    if c:
        h, w = out.shape[:2]
        x0, y0, x1, y1 = [float(v) for v in c]
        out = out[int(y0 * h):max(int(y0 * h) + 1, int(y1 * h)),
                  int(x0 * w):max(int(x0 * w) + 1, int(x1 * w))]
    return np.ascontiguousarray(out)


def apply(arr, params, with_geometry=True, seed=7):
    """Aplica todos os ajustes; 'arr' é RGBA float 0..1. Retorna nova imagem."""
    p = normalize(params)
    if with_geometry:
        arr = geometry(arr, p)
    rgb = arr[..., :3].astype(np.float32).copy()
    alpha = arr[..., 3:4]

    # --- Detalhe que atua antes da cor ---
    if p["denoise"] > 0:
        k = p["denoise"] / 100.0
        blurred = gaussian(rgb, 0.6 + 2.0 * k)
        lum = luminance(rgb)
        edges = np.abs(lum - gaussian_gray(lum, 1.5))
        keep = np.clip(edges * 12.0, 0, 1)[..., None]  # preserva bordas
        smooth = rgb * keep + blurred * (1 - keep)
        rgb = rgb * (1 - k) + smooth * k

    if p["dehaze"] > 0:
        k = p["dehaze"] / 100.0
        dark = np.min(rgb, axis=2)
        atm = np.percentile(dark, 99.5) if dark.size else 1.0
        trans = 1 - 0.9 * k * gaussian_gray(dark, 8) / max(atm, 1e-3)
        trans = np.clip(trans, 0.25, 1)[..., None]
        rgb = (rgb - atm * (1 - trans)) / trans

    # --- Luz ---
    if p["exposure"]:
        rgb = rgb * (2.0 ** p["exposure"])
    if p["brightness"]:
        b = p["brightness"] / 100.0
        rgb = rgb + b * 0.35 * (1 - np.clip(rgb, 0, 1)) if b > 0 else rgb * (1 + b * 0.5)
    if p["contrast"]:
        c = p["contrast"] / 100.0
        f = (1 + c) if c > 0 else (1 + c * 0.7)
        rgb = (rgb - 0.5) * f + 0.5
    if p["highlights"] or p["shadows"]:
        lum = np.clip(luminance(rgb), 0, 1)
        base = gaussian_gray(lum, 6)
        hl = np.clip((base - 0.5) * 2, 0, 1) ** 1.5
        sh = np.clip((0.5 - base) * 2, 0, 1) ** 1.5
        delta = (p["highlights"] / 100.0) * 0.45 * hl + (p["shadows"] / 100.0) * 0.45 * sh
        rgb = rgb + delta[..., None] * np.where(delta[..., None] > 0, 1 - np.clip(rgb, 0, 1), np.clip(rgb, 0, 1) + 0.05)
    if p["whites"] or p["blacks"]:
        w = 1 - p["whites"] / 100.0 * 0.35
        bl = -p["blacks"] / 100.0 * 0.15
        rgb = (rgb - bl) / max(w - bl, 1e-3)

    # --- Níveis ---
    lb, lw, lg = p["levels_black"] / 100.0, p["levels_white"] / 100.0, p["levels_gamma"]
    if lb != 0 or lw != 1 or lg != 1:
        rgb = np.clip((rgb - lb) / max(lw - lb, 1e-3), 0, 1) ** (1.0 / max(lg, 0.05))

    # --- Cor ---
    if p["temperature"] or p["tint"]:
        t = p["temperature"] / 100.0
        ti = p["tint"] / 100.0
        rgb = rgb * np.array([1 + 0.25 * t + 0.08 * ti, 1 - 0.18 * ti, 1 - 0.25 * t + 0.08 * ti], np.float32)
    if p["vibrance"] or p["saturation"]:
        lum = luminance(rgb)[..., None]
        sat_now = (np.max(rgb, axis=2) - np.min(rgb, axis=2))[..., None]
        amt = 1 + p["saturation"] / 100.0
        if p["vibrance"]:
            v = p["vibrance"] / 100.0
            amt = amt + v * (1 - np.clip(sat_now * 1.5, 0, 1))
        rgb = lum + (rgb - lum) * amt

    hsl = p["hsl"]
    if p["hue"] or any(any(v) for v in hsl.values()):
        hsv = rgb_to_hsv(np.clip(rgb, 0, 1))
        h = hsv[..., 0]
        dh = np.zeros_like(h)
        ds = np.zeros_like(h)
        dv = np.zeros_like(h)
        for key, _lab, center in HSL_COLORS:
            vals = hsl.get(key, [0, 0, 0])
            if not any(vals):
                continue
            dist = np.abs(((h - center + 0.5) % 1.0) - 0.5)
            wgt = np.clip(1 - dist / (40 / 360.0), 0, 1) * np.clip(hsv[..., 1] * 3, 0, 1)
            dh += wgt * vals[0] / 360.0
            ds += wgt * vals[1] / 100.0
            dv += wgt * vals[2] / 100.0 * 0.5
        hsv[..., 0] = (h + dh + p["hue"] / 360.0) % 1.0
        hsv[..., 1] = np.clip(hsv[..., 1] * (1 + ds), 0, 1)
        hsv[..., 2] = np.clip(hsv[..., 2] * (1 + dv), 0, 1)
        rgb = hsv_to_rgb(hsv)

    # --- Curva ---
    curve = p["curve"]
    if curve and curve != [[0.0, 0.0], [1.0, 1.0]]:
        lut = _curve_lut(curve)
        rgb = _apply_lut(np.clip(rgb, 0, 1), lut)

    # --- Detalhe ---
    if p["clarity"]:
        c = p["clarity"] / 100.0
        lum = luminance(np.clip(rgb, 0, 1))
        local = lum - gaussian_gray(lum, 18)
        mid = 1 - np.abs(lum - 0.5) * 1.6
        rgb = rgb + (local * c * 1.2 * np.clip(mid, 0, 1))[..., None]
    if p["sharpen"] > 0:
        k = p["sharpen"] / 100.0 * 1.6
        rgb = rgb + (rgb - gaussian(np.clip(rgb, 0, 1), 1.2)) * k

    # --- Efeitos ---
    if p["bw"] > 0:
        lum = luminance(rgb)[..., None]
        rgb = rgb * (1 - p["bw"] / 100.0) + lum * (p["bw"] / 100.0)
    if p["sepia"] > 0:
        k = p["sepia"] / 100.0
        m = np.array([[0.393, 0.769, 0.189], [0.349, 0.686, 0.168], [0.272, 0.534, 0.131]], np.float32)
        rgb = rgb * (1 - k) + (rgb @ m.T) * k
    if p["fade"] > 0:
        k = p["fade"] / 100.0
        rgb = rgb * (1 - 0.3 * k) + 0.12 * k
    if p["vignette"]:
        h, w = rgb.shape[:2]
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        d = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2) / 1.414
        mask = np.clip((d - 0.35) / 0.65, 0, 1) ** 1.8
        v = p["vignette"] / 100.0
        rgb = rgb * (1 - mask[..., None] * v * 0.9) if v > 0 else rgb + (1 - rgb) * mask[..., None] * (-v) * 0.9
    if p["grain"] > 0:
        rng = make_rng(seed)
        n = rng.normal(0, 1, rgb.shape[:2]).astype(np.float32)
        n = gaussian_gray(n * 0.15 + 0.5, 0.6) - 0.5
        rgb = rgb + n[..., None] * (p["grain"] / 100.0) * 0.6

    rgb = np.clip(rgb, 0, 1)
    return np.concatenate([rgb, alpha], axis=2).astype(np.float32)


def apply_masked(arr, params, mask):
    """Aplica ajustes só dentro de uma máscara (float 0..1, H×W)."""
    adj = apply(arr, params, with_geometry=False)
    m = mask[..., None]
    out = arr.copy()
    out[..., :3] = adj[..., :3] * m + arr[..., :3] * (1 - m)
    return out


def histogram(arr, bins=64):
    rgb = np.clip(arr[..., :3], 0, 1)
    a = arr[..., 3] > 0.01
    res = []
    for c in range(3):
        hst, _ = np.histogram(rgb[..., c][a], bins=bins, range=(0, 1))
        res.append(hst)
    hst, _ = np.histogram(luminance(rgb)[a], bins=bins, range=(0, 1))
    res.append(hst)
    return res
