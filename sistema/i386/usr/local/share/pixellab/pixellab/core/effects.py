"""Efeitos profissionais com parâmetros ajustáveis.

Cada efeito declara seus controles (para a janela de pré-visualização ao vivo)
e usa o OpenCV quando disponível, com alternativas em numpy/Pillow.
Parâmetros marcados com "px" são medidos em pixels da imagem original e são
escalados automaticamente na pré-visualização reduzida.
"""
import math

import numpy as np
from PIL import Image, ImageFilter, ImageOps

from . import cvx
from .imaging import np_to_pil, pil_to_np, gaussian, gaussian_gray, luminance, to_u8, make_rng

cv2 = cvx.cv2


def _split(arr):
    return np.clip(arr[..., :3], 0, 1).astype(np.float32), arr[..., 3:4]


def _join(rgb, a):
    return np.concatenate([np.clip(rgb, 0, 1).astype(np.float32), a], 2)


def _hex(c):
    c = c.lstrip("#")
    return np.array([int(c[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], np.float32)


def _remap(arr, mx, my):
    if cvx.HAVE_CV:
        return cv2.remap(arr.astype(np.float32), mx.astype(np.float32), my.astype(np.float32),
                         cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    h, w = arr.shape[:2]
    return arr[np.clip(my, 0, h - 1).astype(np.int32), np.clip(mx, 0, w - 1).astype(np.int32)]


# ------------------------------------------------------------------ desfoques
def blur_gaussian(arr, radius=6):
    return gaussian(arr, radius)


def _disc(r):
    r = max(1, int(round(r)))
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
    k = np.clip(r + 0.5 - np.hypot(xx, yy), 0, 1).astype(np.float32)
    return k / k.sum()


def blur_lens(arr, radius=10, highlights=40):
    """Desfoque de lente (bokeh): disco de abertura em luz linear, com realces brilhantes."""
    rgb, a = _split(arr)
    lin = rgb ** 2.2
    lum = luminance(rgb)
    boost = 1 + (highlights / 100.0) * 6 * np.clip((lum - 0.75) / 0.25, 0, 1) ** 2
    lin = lin * boost[..., None]
    if cvx.HAVE_CV:
        k = _disc(radius)
        out = cv2.filter2D(lin, -1, k, borderType=cv2.BORDER_REFLECT)
        norm = cv2.filter2D(boost.astype(np.float32), -1, k, borderType=cv2.BORDER_REFLECT)
    else:
        out = gaussian(lin, radius * 0.6)
        norm = gaussian_gray(boost.astype(np.float32), radius * 0.6)
    out = out / np.maximum(norm, 1e-4)[..., None] * (1 + highlights / 300.0)
    return _join(np.clip(out, 0, 1) ** (1 / 2.2), a)


def blur_motion(arr, length=25, angle=0):
    length = max(2, int(length))
    if cvx.HAVE_CV:
        k = np.zeros((length, length), np.float32)
        k[length // 2, :] = 1.0
        M = cv2.getRotationMatrix2D((length / 2 - 0.5, length / 2 - 0.5), angle, 1.0)
        k = cv2.warpAffine(k, M, (length, length))
        k /= max(k.sum(), 1e-6)
        return cv2.filter2D(arr.astype(np.float32), -1, k, borderType=cv2.BORDER_REFLECT)
    k = np.zeros((length, length), np.float32)
    k[length // 2, :] = 1.0
    kn = np.asarray(Image.fromarray(to_u8(k), "L").rotate(angle, Image.BILINEAR), np.float32)
    kn /= max(kn.sum(), 1e-6)
    out = np.zeros_like(arr)
    pad = length // 2
    padded = np.pad(arr, ((pad, pad), (pad, pad), (0, 0)), mode="edge")
    ys, xs = np.nonzero(kn > 0.002)
    h, w = arr.shape[:2]
    for y, x in zip(ys, xs):
        out += padded[y:y + h, x:x + w] * kn[y, x]
    return out / max(kn[ys, xs].sum(), 1e-6)


def blur_zoom(arr, amount=15, cx=50, cy=50):
    h, w = arr.shape[:2]
    c = (w * cx / 100.0, h * cy / 100.0)
    steps = 14
    acc = np.zeros_like(arr, dtype=np.float32)
    for i in range(steps):
        s = 1 + (amount / 100.0) * i / steps
        if cvx.HAVE_CV:
            M = cv2.getRotationMatrix2D(c, 0, s)
            acc += cv2.warpAffine(arr.astype(np.float32), M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        else:
            yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
            acc += _remap(arr, c[0] + (xx - c[0]) / s, c[1] + (yy - c[1]) / s)
    return acc / steps


def blur_spin(arr, angle=10, cx=50, cy=50):
    h, w = arr.shape[:2]
    c = (w * cx / 100.0, h * cy / 100.0)
    steps = 14
    acc = np.zeros_like(arr, dtype=np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    for i in range(steps):
        t = math.radians(angle * (i / (steps - 1.0) - 0.5))
        ct, st = math.cos(t), math.sin(t)
        dx, dy = xx - c[0], yy - c[1]
        acc += _remap(arr, c[0] + dx * ct - dy * st, c[1] + dx * st + dy * ct)
    return acc / steps


def tilt_shift(arr, position=55, band=18, radius=10):
    h = arr.shape[0]
    bl = blur_lens(arr, radius, 30)
    y = np.linspace(0, 1, h)[:, None, None]
    m = np.clip((np.abs(y - position / 100.0) - band / 200.0) / 0.18, 0, 1).astype(np.float32)
    out = arr * (1 - m) + bl * m
    rgb, a = _split(out)
    lum = luminance(rgb)[..., None]          # cores um pouco mais vivas, como em maquetes
    return _join(lum + (rgb - lum) * 1.15, a)


# ------------------------------------------------------------------ detalhe
def unsharp(arr, amount=80, radius=1.5, threshold=2):
    rgb, a = _split(arr)
    bl = gaussian(rgb, radius)
    diff = rgb - bl
    mask = (np.abs(luminance(diff)) * 255 >= threshold).astype(np.float32)[..., None]
    return _join(rgb + diff * (amount / 100.0) * 1.5 * mask, a)


def high_pass(arr, radius=4):
    rgb, a = _split(arr)
    return _join(0.5 + (rgb - gaussian(rgb, radius)) * 1.5, a)


def detail_enhance(arr, strength=50, smoothness=15):
    rgb, a = _split(arr)
    if cvx.HAVE_CV:
        out = cvx.f32(cv2.detailEnhance(cvx.u8(rgb), sigma_s=smoothness, sigma_r=0.05 + strength / 400.0))
        return _join(rgb + (out - rgb) * min(1, strength / 50.0), a)
    return unsharp(arr, strength * 1.2, smoothness / 5.0, 0)


def denoise(arr, strength=50):
    from .smart import denoise as dn
    return dn(arr, strength)


# ------------------------------------------------------------------ estilizar
def pixelate(arr, size=14):
    size = max(2, int(size))
    h, w = arr.shape[:2]
    if cvx.HAVE_CV:
        small = cv2.resize(arr.astype(np.float32), (max(1, w // size), max(1, h // size)), interpolation=cv2.INTER_AREA)
        return cv2.resize(small, (w, h), interpolation=cv2.INTER_NEAREST)
    im = np_to_pil(arr)
    small = im.resize((max(1, w // size), max(1, h // size)), Image.BILINEAR)
    return pil_to_np(small.resize((w, h), Image.NEAREST))


def posterize(arr, levels=5):
    rgb, a = _split(arr)
    levels = max(2, int(levels))
    return _join(np.round(rgb * (levels - 1)) / (levels - 1), a)


def halftone(arr, cell=8):
    rgb, a = _split(arr)
    cell = max(3, int(cell))
    h, w = rgb.shape[:2]
    g = luminance(rgb)
    small = np.asarray(Image.fromarray(to_u8(g)).resize((max(1, w // cell), max(1, h // cell)), Image.BILINEAR), np.float32) / 255.0
    yy, xx = np.mgrid[0:h, 0:w]
    cy = (yy // cell).clip(0, small.shape[0] - 1)
    cx = (xx // cell).clip(0, small.shape[1] - 1)
    r = np.sqrt(np.clip(1 - small[cy, cx], 0, 1) / math.pi) * cell * 1.05   # área do ponto ∝ tom
    d = np.hypot((yy % cell) - cell / 2 + 0.5, (xx % cell) - cell / 2 + 0.5)
    dot = np.clip(d - r + 0.5, 0, 1)[..., None]
    return _join(np.repeat(dot, 3, 2), a)


def emboss(arr, strength=100, angle=135):
    rgb, a = _split(arr)
    g = luminance(rgb)
    t = math.radians(angle)
    if cvx.HAVE_CV:
        gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3)
        gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)
    else:
        gy, gx = np.gradient(g)
        gx, gy = gx * 4, gy * 4
    e = 0.5 + (gx * math.cos(t) + gy * math.sin(t)) * (strength / 100.0) * 0.5
    return _join(np.repeat(np.clip(e, 0, 1)[..., None], 3, 2), a)


def edges(arr, sensitivity=50, invert=False):
    rgb, a = _split(arr)
    g = luminance(gaussian(rgb, 0.8))
    if cvx.HAVE_CV:
        gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3)
        gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)
    else:
        gy, gx = np.gradient(g)
        gx, gy = gx * 4, gy * 4
    mag = np.clip(np.hypot(gx, gy) * (0.5 + sensitivity / 25.0), 0, 1)
    if invert:
        mag = 1 - mag
    return _join(np.repeat(mag[..., None], 3, 2), a)


def glow(arr, radius=14, amount=60, threshold=60):
    rgb, a = _split(arr)
    t = threshold / 100.0
    bright = np.clip((rgb - t) / max(1 - t, 0.05), 0, 1)
    gl = gaussian(bright, radius) * 0.6 + gaussian(bright, radius * 3) * 0.4
    return _join(1 - (1 - rgb) * (1 - gl * amount / 100.0), a)


def neon(arr, intensity=70, color="#c158ff"):
    rgb, a = _split(arr)
    e = edges(arr, 60)[..., :3]
    c = _hex(color)
    core = e * (0.6 + 0.4 * c)
    halo = gaussian(e * c, 4) * 1.6 + gaussian(e * c, 12) * 1.2
    out = rgb * 0.12 + (core + halo) * (intensity / 70.0)
    return _join(out, a)


def chromatic(arr, shift=4):
    shift = int(round(shift))
    out = arr.copy()
    out[..., 0] = np.roll(arr[..., 0], shift, axis=1)
    out[..., 2] = np.roll(arr[..., 2], -shift, axis=1)
    return out


def film_grain(arr, amount=35, size=1.2):
    rgb, a = _split(arr)
    rng = make_rng(11)
    n = rng.normal(0, 1, rgb.shape[:2]).astype(np.float32)
    n = gaussian_gray(n, size * 0.6)
    n = n / max(float(n.std()), 1e-6)
    lum = luminance(rgb)
    w = 1 - np.abs(lum - 0.45) * 1.2          # grão mais visível nos meios-tons, como em filme
    return _join(rgb + (n * np.clip(w, 0.2, 1) * amount / 100.0 * 0.12)[..., None], a)


def vignette(arr, amount=50, size=60, softness=60):
    rgb, a = _split(arr)
    h, w = rgb.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2) / 1.414
    start = size / 100.0 * 0.8
    m = np.clip((d - start) / max(0.05, softness / 100.0), 0, 1) ** 1.5
    v = amount / 100.0
    out = rgb * (1 - m[..., None] * v) if v >= 0 else rgb + (1 - rgb) * m[..., None] * (-v)
    return _join(out, a)


# ------------------------------------------------------------------ artísticos
def sketch(arr, strength=1.0, detail=60, shade=4, colored=False):
    """Esboço a lápis por "subexposição de cor" (traço limpo) com textura de papel."""
    rgb, a = _split(arr)
    g = luminance(rgb)
    radius = 1.5 + detail / 12.0
    inv = gaussian_gray(1 - g, radius)
    dodge = np.clip(g / np.maximum(1 - inv, 1e-3), 0, 1)
    dodge = dodge ** (1.0 + shade / 4.0 * strength)              # sombreamento
    rng = make_rng(5)
    grainy = gaussian_gray(rng.random(g.shape).astype(np.float32), 0.7)
    dodge = np.clip(dodge * (0.96 + 0.06 * grainy), 0, 1)
    if colored:
        lum = luminance(rgb)[..., None]
        tint = np.clip(0.55 + (rgb - lum) * 1.4, 0, 1)
        return _join(dodge[..., None] * (0.35 + 0.65 * tint), a)
    return _join(np.repeat(dodge[..., None], 3, 2), a)


def _paper(shape, seed=3):
    rng = make_rng(seed)
    fine = gaussian(rng.random(shape[:2] + (1,)).astype(np.float32), 1.2)
    coarse = gaussian(rng.random(shape[:2] + (1,)).astype(np.float32), 8)
    return (fine - 0.5) * 0.08 + (coarse - 0.5) * 0.12


def watercolor(arr, smoothness=60, spread=45, texture=50):
    """Aquarela: manchas suaves preservando formas, pigmento nas bordas e papel."""
    rgb, a = _split(arr)
    if cvx.HAVE_CV:
        base = cvx.f32(cv2.edgePreservingFilter(cvx.u8(rgb), flags=cv2.RECURS_FILTER,
                                                sigma_s=max(1, smoothness), sigma_r=0.15 + spread / 300.0))
    else:
        im = np_to_pil(np.concatenate([rgb, np.ones_like(a)], 2)).convert("RGB")
        base = pil_to_np(im.filter(ImageFilter.MedianFilter(5)).filter(ImageFilter.SMOOTH_MORE))[..., :3]
    levels = 6 + int((100 - spread) / 10)
    q = np.round(base * levels) / levels
    pools = gaussian(base * 0.55 + q * 0.45, 1.2 + spread / 40.0)     # tinta que escorre
    lum = luminance(pools)
    edge = np.abs(lum - luminance(gaussian(pools, 2.5)))
    out = pools * (1 - np.clip(edge * 3.0, 0, 0.25))[..., None]
    out = out * 0.88 + 0.11                                            # transparência da tinta
    out = out + _paper(rgb.shape) * (texture / 50.0)
    return _join(out, a)


def _kuwahara(rgb, r):
    """Filtro de Kuwahara (aspecto de pintura) sem módulos extras."""
    lum = luminance(rgb)
    means, vars_ = [], []
    for dy in (-r, 0):
        for dx in (-r, 0):
            m = np.roll(np.roll(cvx.box(rgb, r // 2 + 1), -dy - r // 2, 0), -dx - r // 2, 1)
            l1 = np.roll(np.roll(cvx.box(lum, r // 2 + 1), -dy - r // 2, 0), -dx - r // 2, 1)
            l2 = np.roll(np.roll(cvx.box(lum * lum, r // 2 + 1), -dy - r // 2, 0), -dx - r // 2, 1)
            means.append(m)
            vars_.append(l2 - l1 * l1)
    idx = np.argmin(np.stack(vars_), 0)
    out = np.zeros_like(rgb)
    for i in range(4):
        out = np.where((idx == i)[..., None], means[i], out)
    return out


def oil_paint(arr, size=6, detail=1):
    rgb, a = _split(arr)
    size = max(2, int(size))
    if cvx.HAVE_CONTRIB and hasattr(cv2.xphoto, "oilPainting"):
        out = cvx.f32(cv2.xphoto.oilPainting(cvx.u8(rgb), size, max(1, int(detail)), cv2.COLOR_RGB2Lab))
    else:
        out = _kuwahara(rgb, size)
    return _join(unsharp(_join(out, a), 40, 1.0, 0)[..., :3], a)


def cartoon(arr, smoothness=6, line=2, colors=7):
    rgb, a = _split(arr)
    if cvx.HAVE_CV:
        img = cvx.u8(rgb)
        for _ in range(max(1, int(smoothness // 2))):
            img = cv2.bilateralFilter(img, 9, 40, 9)
        q = np.round(cvx.f32(img) * (colors - 1)) / (colors - 1)
        gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)          # bordas do quadro já suavizado
        gray = cv2.medianBlur(gray, 7)
        e = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY, 15, 9 - min(line, 6))
        if line > 2:
            e = cv2.erode(e, np.ones((2, 2), np.uint8), iterations=int(line // 2))
        return _join(q * cvx.f32(e)[..., None], a)
    smooth = pil_to_np(np_to_pil(arr).convert("RGB").filter(ImageFilter.MedianFilter(5)))[..., :3]
    q = np.round(smooth * (colors - 1)) / (colors - 1)
    e = edges(arr, 50)[..., :3].mean(2)
    return _join(q * (e < 0.35).astype(np.float32)[..., None], a)


# ------------------------------------------------------------------ cor
def duotone(arr, dark="#1a0d4d", light="#ffc066"):
    rgb, a = _split(arr)
    g = luminance(rgb)[..., None]
    return _join(_hex(dark) * (1 - g) + _hex(light) * g, a)


def invert(arr):
    rgb, a = _split(arr)
    return _join(1 - rgb, a)


def color_overlay(arr, color="#ff5c8a", amount=35):
    rgb, a = _split(arr)
    c = _hex(color)
    over = np.where(rgb < 0.5, 2 * rgb * c, 1 - 2 * (1 - rgb) * (1 - c))
    return _join(rgb + (over - rgb) * amount / 100.0, a)


# ------------------------------------------------------------------ distorção
def swirl(arr, strength=180, radius=50):
    h, w = arr.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = w / 2, h / 2
    dx, dy = xx - cx, yy - cy
    r = np.hypot(dx, dy)
    R = min(w, h) * radius / 100.0
    ang = math.radians(strength) * np.clip(1 - r / max(R, 1), 0, 1) ** 2
    th = np.arctan2(dy, dx) + ang
    return _remap(arr, cx + r * np.cos(th), cy + r * np.sin(th))


def bulge(arr, strength=50, radius=45):
    h, w = arr.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = w / 2, h / 2
    R = min(w, h) * radius / 100.0
    dx, dy = xx - cx, yy - cy
    r = np.hypot(dx, dy) / max(R, 1)
    k = strength / 100.0
    f = np.where(r < 1, np.power(np.clip(r, 1e-6, 1), k), 1.0)
    return _remap(arr, cx + dx * f, cy + dy * f)


def ripple(arr, amplitude=8, wavelength=40):
    h, w = arr.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    wl = max(2.0, wavelength)
    return _remap(arr, xx + amplitude * np.sin(yy / wl * 2 * math.pi), yy + amplitude * np.sin(xx / wl * 2 * math.pi))


# ------------------------------------------------------------------ catálogo
def P(key, label, lo, hi, default, kind="int", px=False):
    return {"key": key, "label": label, "min": lo, "max": hi, "default": default, "type": kind, "px": px}


def C(key, label, default):
    return {"key": key, "label": label, "default": default, "type": "color"}


def B(key, label, default=False):
    return {"key": key, "label": label, "default": default, "type": "bool"}


# (id, nome, categoria, função, parâmetros)
EFFECTS = [
    ("blur", "Desfoque gaussiano", "Desfoque", blur_gaussian, [P("radius", "Raio", 1, 200, 6, "float", True)]),
    ("lens", "Desfoque de lente (bokeh)", "Desfoque", blur_lens,
     [P("radius", "Raio", 1, 120, 10, "int", True), P("highlights", "Realces brilhantes", 0, 100, 40)]),
    ("motion", "Desfoque de movimento", "Desfoque", blur_motion,
     [P("length", "Distância", 2, 400, 25, "int", True), P("angle", "Ângulo", -180, 180, 0)]),
    ("zoom", "Desfoque de zoom", "Desfoque", blur_zoom,
     [P("amount", "Intensidade", 1, 60, 15), P("cx", "Centro horizontal (%)", 0, 100, 50), P("cy", "Centro vertical (%)", 0, 100, 50)]),
    ("spin", "Desfoque de giro", "Desfoque", blur_spin,
     [P("angle", "Ângulo", 1, 60, 10), P("cx", "Centro horizontal (%)", 0, 100, 50), P("cy", "Centro vertical (%)", 0, 100, 50)]),
    ("tilt", "Miniatura (tilt-shift)", "Desfoque", tilt_shift,
     [P("position", "Posição do foco (%)", 0, 100, 55), P("band", "Faixa nítida (%)", 2, 80, 18),
      P("radius", "Desfoque", 2, 60, 10, "int", True)]),
    ("unsharp", "Nitidez (máscara de nitidez)", "Detalhe", unsharp,
     [P("amount", "Quantidade", 0, 300, 80), P("radius", "Raio", 0.3, 10, 1.5, "float", True), P("threshold", "Limiar", 0, 40, 2)]),
    ("detail", "Realçar detalhes", "Detalhe", detail_enhance,
     [P("strength", "Intensidade", 0, 100, 50), P("smoothness", "Escala", 5, 100, 15)]),
    ("highpass", "Passa-alta", "Detalhe", high_pass, [P("radius", "Raio", 1, 50, 4, "float", True)]),
    ("denoise", "Reduzir ruído", "Detalhe", denoise, [P("strength", "Força", 1, 100, 50)]),
    ("pixelate", "Pixelizar", "Estilizar", pixelate, [P("size", "Tamanho do bloco", 2, 200, 14, "int", True)]),
    ("posterize", "Posterizar", "Estilizar", posterize, [P("levels", "Níveis", 2, 32, 5)]),
    ("halftone", "Retícula (meio-tom)", "Estilizar", halftone, [P("cell", "Célula", 3, 60, 8, "int", True)]),
    ("emboss", "Relevo", "Estilizar", emboss, [P("strength", "Intensidade", 10, 400, 100), P("angle", "Direção da luz", -180, 180, 135)]),
    ("edges", "Detectar bordas", "Estilizar", edges, [P("sensitivity", "Sensibilidade", 1, 100, 50), B("invert", "Inverter (traço escuro)")]),
    ("glow", "Brilho difuso", "Estilizar", glow,
     [P("radius", "Raio", 2, 100, 14, "int", True), P("amount", "Intensidade", 0, 100, 60), P("threshold", "Limiar", 0, 95, 60)]),
    ("neon", "Neon", "Estilizar", neon, [P("intensity", "Intensidade", 10, 150, 70), C("color", "Cor", "#c158ff")]),
    ("chromatic", "Aberração cromática", "Estilizar", chromatic, [P("shift", "Deslocamento", 1, 40, 4, "int", True)]),
    ("grain", "Granulação de filme", "Estilizar", film_grain, [P("amount", "Quantidade", 0, 100, 35), P("size", "Tamanho", 0.5, 5, 1.2, "float", True)]),
    ("vignette", "Vinheta", "Estilizar", vignette,
     [P("amount", "Quantidade", -100, 100, 50), P("size", "Tamanho", 0, 100, 60), P("softness", "Suavidade", 5, 100, 60)]),
    ("sketch", "Esboço a lápis", "Artístico", sketch,
     [P("detail", "Detalhe", 5, 200, 60), P("shade", "Sombreamento", 0, 20, 4), B("colored", "Lápis de cor")]),
    ("watercolor", "Aquarela", "Artístico", watercolor,
     [P("smoothness", "Suavização", 5, 200, 60), P("spread", "Manchas", 0, 100, 45), P("texture", "Textura do papel", 0, 100, 50)]),
    ("oil", "Pintura a óleo", "Artístico", oil_paint, [P("size", "Pincelada", 2, 20, 6, "int", True), P("detail", "Detalhe", 1, 10, 1)]),
    ("cartoon", "Desenho animado", "Artístico", cartoon,
     [P("smoothness", "Suavização", 1, 16, 6), P("line", "Traço", 0, 8, 2), P("colors", "Cores", 3, 16, 7)]),
    ("duotone", "Duotone", "Cor", duotone, [C("dark", "Cor das sombras", "#1a0d4d"), C("light", "Cor dos realces", "#ffc066")]),
    ("overlay", "Sobrepor cor", "Cor", color_overlay, [C("color", "Cor", "#ff5c8a"), P("amount", "Intensidade", 0, 100, 35)]),
    ("invert", "Inverter cores", "Cor", invert, []),
    ("swirl", "Redemoinho", "Distorção", swirl, [P("strength", "Ângulo", -720, 720, 180), P("radius", "Raio (%)", 5, 100, 50)]),
    ("bulge", "Lente (esfera)", "Distorção", bulge, [P("strength", "Intensidade", -100, 100, 50), P("radius", "Raio (%)", 5, 100, 45)]),
    ("ripple", "Ondulação", "Distorção", ripple,
     [P("amplitude", "Amplitude", 1, 60, 8, "int", True), P("wavelength", "Comprimento", 4, 300, 40, "int", True)]),
]

EFFECTS_BY_ID = {e[0]: e for e in EFFECTS}


def defaults(eid):
    return {p["key"]: p["default"] for p in EFFECTS_BY_ID[eid][4]}


def run(eid, arr, params=None, scale=1.0):
    """Executa um efeito; 'scale' corrige parâmetros em pixels na pré-visualização reduzida."""
    e = EFFECTS_BY_ID[eid]
    p = defaults(eid)
    if params:
        p.update(params)
    if scale != 1.0:
        for spec in e[4]:
            if spec.get("px"):
                v = p[spec["key"]] * scale
                p[spec["key"]] = max(spec["min"] * scale, v) if spec["type"] == "float" else max(1, int(round(v)))
    return e[3](arr, **p).astype(np.float32)
