"""Ferramentas inteligentes que rodam localmente, sem internet.

* aprimoramento automático (analisa o histograma e sugere ajustes)
* remoção de fundo / seleção de objeto
* varinha mágica (seleção por cor)
* reparo (preenchimento de áreas por difusão)
* super-resolução (ampliação com reforço de bordas)
* paleta de cores dominante
"""
import numpy as np
from PIL import Image

from .imaging import (make_rng, luminance, gaussian, gaussian_gray, resize, np_to_pil,
                      pil_to_np, to_u8, rgb_to_hsv)


# ---------------------------------------------------------------- aprimorar
# Coeficientes do aprimoramento automático. Os valores de calibration.json foram
# ajustados por dados (tests/calibrate.py): fotos de licença livre degradadas de
# propósito e o algoritmo otimizado para devolvê-las ao original.
COEF = {"target": 0.45, "ev_gain": 0.7, "ev_max": 1.5, "black_gain": 200, "black_cap": 35,
        "white_gain": 180, "white_cap": 40, "sh_gain": 150, "sh_cap": 60, "hl_gain": 250, "hl_cap": 60,
        "con_ref": 0.75, "con_gain": 80, "con_cap": 35, "temp_gain": 80, "temp_cap": 25,
        "tint_gain": 100, "tint_cap": 20, "wb_p": 1.0, "vib_ref": 0.4, "vib_gain": 120, "vib_cap": 40,
        "clarity": 10, "sharpen": 15, "lv_low": 0.5, "lv_high": 99.5, "lv_gain": 0.0, "sat_gain": 0.0, "sat_ref": 0.3}


def _load_calibration():
    import json
    import os
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "calibration.json")
    try:
        with open(p, "r", encoding="utf-8") as f:
            COEF.update(json.load(f).get("auto_enhance", {}))
    except (OSError, ValueError):
        pass


_load_calibration()


def auto_enhance(arr, coef=None):
    """Retorna um dicionário de ajustes sugeridos para a imagem."""
    c = dict(COEF)
    if coef:
        c.update(coef)
    h, w = arr.shape[:2]
    if max(h, w) > 512:            # estatísticas numa versão reduzida: rápido em qualquer máquina
        k = 512.0 / max(h, w)
        arr = resize(arr, w * k, h * k, "bilinear")
    rgb = np.clip(arr[..., :3], 0, 1)
    a = arr[..., 3] > 0.05
    if not a.any():
        return {}
    px = rgb[a]
    lum = luminance(px)
    p1, p50, p99 = np.percentile(lum, [1, 50, 99])
    params = {}
    if p50 > 0.01:
        ev = float(np.clip(np.log2(c["target"] / p50), -c["ev_max"], c["ev_max"])) * c["ev_gain"]
        if abs(ev) > 0.05:
            params["exposure"] = round(ev, 2)
    if p1 > 0.02:
        params["blacks"] = int(np.clip(p1 * c["black_gain"], 0, c["black_cap"]))
    if p99 < 0.96:
        params["whites"] = int(np.clip((0.97 - p99) * c["white_gain"], 0, c["white_cap"]))
    dark = float(np.mean(lum < 0.15))
    bright = float(np.mean(lum > 0.9))
    if dark > 0.12:
        params["shadows"] = int(np.clip(dark * c["sh_gain"], 5, c["sh_cap"]))
    if bright > 0.06:
        params["highlights"] = -int(np.clip(bright * c["hl_gain"], 5, c["hl_cap"]))
    spread = p99 - p1
    if spread < c["con_ref"]:
        params["contrast"] = int(np.clip((c["con_ref"] - spread) * c["con_gain"], 0, c["con_cap"]))
    # balanço de branco: "shades of gray" (p=1 equivale ao mundo cinza)
    mid = (lum > 0.12) & (lum < 0.88)
    if mid.sum() > 50:
        pp = max(1.0, float(c["wb_p"]))
        m = np.mean(px[mid] ** pp, 0) ** (1.0 / pp)
        g = m.mean()
        temp = (m[2] - m[0]) / max(g, 1e-3)
        tint = (m[1] - (m[0] + m[2]) / 2) / max(g, 1e-3)
        t = int(np.clip(temp * c["temp_gain"], -c["temp_cap"], c["temp_cap"]))
        ti = int(np.clip(-tint * c["tint_gain"], -c["tint_cap"], c["tint_cap"]))
        if abs(t) > 2:
            params["temperature"] = t
        if abs(ti) > 2:
            params["tint"] = ti
    sat = rgb_to_hsv(px[None])[0, :, 1].mean()
    if sat < c["vib_ref"]:
        params["vibrance"] = int(np.clip((c["vib_ref"] - sat) * c["vib_gain"], 0, c["vib_cap"]))
    # níveis: leva o ponto preto/branco reais aos extremos (corrige névoa e desbotamento)
    if c["lv_gain"] > 0:
        lo, hi = np.percentile(px, [c["lv_low"], c["lv_high"]])
        params["levels_black"] = int(np.clip(lo * 100 * c["lv_gain"], 0, 40))
        params["levels_white"] = int(np.clip(100 - (1 - hi) * 100 * c["lv_gain"], 60, 100))
    if c["sat_gain"] > 0 and sat < c["sat_ref"]:
        params["saturation"] = int(np.clip((c["sat_ref"] - sat) * c["sat_gain"], 0, 40))
    if c["clarity"]:
        params["clarity"] = int(c["clarity"])
    if c["sharpen"]:
        params["sharpen"] = int(c["sharpen"])
    return params


# ---------------------------------------------------------------- seleção
def color_distance(rgb, ref):
    d = rgb - np.asarray(ref, np.float32)
    return np.sqrt((d * d).sum(-1)) / 1.732


def _grow(seed, allowed, max_iter=4000):
    """Crescimento de região (preenchimento) limitado por 'allowed'."""
    from . import cvx
    if cvx.HAVE_CV:   # componentes conectados: instantâneo mesmo em fotos grandes
        n, labels = cvx.cv2.connectedComponents(allowed.astype(np.uint8), connectivity=4)
        keep = np.unique(labels[seed & allowed])
        keep = keep[keep > 0]
        return np.isin(labels, keep)
    cur = seed & allowed
    for _ in range(max_iter):
        nxt = cur.copy()
        nxt[1:] |= cur[:-1]
        nxt[:-1] |= cur[1:]
        nxt[:, 1:] |= cur[:, :-1]
        nxt[:, :-1] |= cur[:, 1:]
        nxt &= allowed
        if (nxt == cur).all():
            break
        cur = nxt
    return cur


def magic_wand(arr, x, y, tolerance=0.15, contiguous=True):
    """Seleciona pixels de cor parecida com a do ponto (x, y). Retorna máscara float."""
    h, w = arr.shape[:2]
    x = int(np.clip(x, 0, w - 1))
    y = int(np.clip(y, 0, h - 1))
    # trabalha em resolução reduzida para ser rápido
    scale = min(1.0, 600.0 / max(h, w))
    small = resize(arr, w * scale, h * scale, "bilinear") if scale < 1 else arr
    sh, sw = small.shape[:2]
    sx, sy = int(x * scale), int(y * scale)
    sx, sy = min(sx, sw - 1), min(sy, sh - 1)
    ref = small[sy, sx, :3]
    allowed = color_distance(small[..., :3], ref) <= tolerance
    if contiguous:
        seed = np.zeros_like(allowed)
        seed[sy, sx] = True
        m = _grow(seed, allowed)
    else:
        m = allowed
    mask = m.astype(np.float32)
    if scale < 1:
        mask = np.asarray(Image.fromarray(to_u8(mask)).resize((w, h), Image.BILINEAR), np.float32) / 255.0
    return mask


def subject_mask_heuristic(arr, softness=2.0):
    """Estima o objeto principal separando-o do fundo.

    Combina: cor de fundo estimada pelas bordas, crescimento de região a partir
    das bordas, saliência central e transparência existente.
    """
    h, w = arr.shape[:2]
    scale = min(1.0, 480.0 / max(h, w))
    small = resize(arr, w * scale, h * scale, "bilinear") if scale < 1 else arr
    sh, sw = small.shape[:2]
    rgb = gaussian(small[..., :3], 1.0)

    border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]], 0)
    # agrupa as cores da borda em até 4 grupos (k-médias simples)
    k = 4
    rng = make_rng(1)
    cent = border[rng.choice(len(border), k, replace=False)]
    for _ in range(8):
        d = ((border[:, None, :] - cent[None]) ** 2).sum(-1)
        lab = d.argmin(1)
        for i in range(k):
            sel = border[lab == i]
            if len(sel):
                cent[i] = sel.mean(0)
    dist = np.min(np.stack([color_distance(rgb, c) for c in cent]), 0)

    # limiar adaptativo
    bd = np.concatenate([dist[0], dist[-1], dist[:, 0], dist[:, -1]])
    thr = float(np.clip(np.percentile(bd, 90) * 1.6 + 0.04, 0.06, 0.35))
    similar = dist < thr
    seed = np.zeros_like(similar)
    seed[0, :] = seed[-1, :] = seed[:, 0] = seed[:, -1] = True
    bg = _grow(seed, similar)

    fg = (~bg).astype(np.float32)
    # remove ilhas pequenas e preenche buracos (fechamento morfológico simples)
    fgi = Image.fromarray(to_u8(fg))
    from PIL import ImageFilter
    fgi = fgi.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(3))
    fg = np.asarray(fgi, np.float32) / 255.0
    # bordas suaves proporcionais à distância de cor
    edge_soft = np.clip((dist - thr * 0.6) / (thr * 0.8), 0, 1)
    fg = np.maximum(fg * np.clip(edge_soft + 0.5, 0, 1), 0)
    if softness > 0:
        fg = gaussian_gray(fg, softness * scale + 0.6)
    fg = np.clip((fg - 0.15) / 0.7, 0, 1)

    if small[..., 3].min() < 0.99:
        fg = fg * small[..., 3]
    if scale < 1:
        fg = np.asarray(Image.fromarray(to_u8(fg)).resize((w, h), Image.BILINEAR), np.float32) / 255.0
    return fg


def subject_mask(arr, quality="auto", detail=1.0, shift=0.0, feather=0.0):
    """Máscara do objeto principal (rede neural local + refinamento de borda)."""
    from .ai import segment
    return segment.subject_mask(arr, quality, detail, shift, feather)


def remove_background(arr, quality="auto", detail=1.0, decon=True):
    """Imagem com fundo transparente (atalho; o Editor usa máscara de camada)."""
    from .ai import segment
    out, m = segment.remove_background(arr, quality, detail, decon)
    out[..., 3] = out[..., 3] * m
    return out


# ---------------------------------------------------------------- reparo
def _diffuse(img, msk, iters):
    for _ in range(iters):
        avg = (np.roll(img, 1, 0) + np.roll(img, -1, 0) +
               np.roll(img, 1, 1) + np.roll(img, -1, 1)) / 4.0
        img[msk] = avg[msk]
    return img


def repair_diffusion(arr, mask, iterations=None):
    """Preenche a área marcada (mask>0.5) a partir dos pixels vizinhos.

    Difusão em duas escalas (estrutura geral + detalhe) com reposição de
    textura: rápido e suficiente para remover manchas, fios, pequenos objetos
    e imperfeições.
    """
    m = mask > 0.5
    if not m.any():
        return arr.copy()
    ys, xs = np.nonzero(m)
    pad = 24
    y0, y1 = max(0, ys.min() - pad), min(arr.shape[0], ys.max() + pad + 1)
    x0, x1 = max(0, xs.min() - pad), min(arr.shape[1], xs.max() + pad + 1)
    reg = arr[y0:y1, x0:x1].copy()
    mm = m[y0:y1, x0:x1]
    known = ~mm
    fill = reg.copy()
    if known.any():
        fill[mm] = reg[known].mean(0)
    hh, ww = reg.shape[:2]
    if min(hh, ww) > 24:
        k = 4
        small = resize(fill, ww / k, hh / k, "bilinear")
        sm = np.asarray(Image.fromarray(to_u8(mm.astype(np.float32))).resize(
            (small.shape[1], small.shape[0]), Image.BILINEAR)) > 20
        small = _diffuse(small, sm, 150)
        up = resize(small, ww, hh, "bilinear")
        fill[mm] = up[mm]
    it = iterations or int(40 + max(hh, ww) * 0.5)
    fill = _diffuse(fill, mm, it)
    # textura: devolve um pouco do grão local para a área não ficar lisa
    if known.any():
        hp = reg[..., :3] - gaussian(reg, 1.5)[..., :3]
        amp = float(np.std(hp[known]))
        rng = make_rng(5)
        fill[..., :3][mm] += rng.normal(0, amp * 0.8, (int(mm.sum()), 3)).astype(np.float32)
    soft = np.clip(gaussian_gray(mm.astype(np.float32), 1.2) * 1.5, 0, 1)[..., None]
    out = arr.copy()
    out[y0:y1, x0:x1] = np.clip(fill * soft + reg * (1 - soft), 0, 1)
    return out


def repair(arr, mask, prefer="auto"):
    """Remove o que estiver marcado na máscara (IA LaMa / conteúdo / difusão)."""
    from .ai import inpaint
    return inpaint.inpaint(arr, mask, prefer)


# ---------------------------------------------------------------- ampliar
def super_resolution(arr, factor=2, progress=None, cancelled=None):
    """Amplia com Real-ESRGAN (quando instalado) ou método clássico."""
    from .ai import upscale
    return upscale.upscale(arr, factor, progress, cancelled)


def super_resolution_classic(arr, factor=2):
    """Amplia a imagem preservando bordas (Lanczos + nitidez adaptativa)."""
    h, w = arr.shape[:2]
    up = resize(arr, w * factor, h * factor, "lanczos")
    rgb = up[..., :3]
    lum = luminance(rgb)
    detail = lum - gaussian_gray(lum, 1.0 * factor)
    edge = np.clip(np.abs(detail) * 10, 0, 1)
    rgb = rgb + (rgb - gaussian(rgb, 0.8 * factor)) * (0.6 + 0.6 * edge[..., None])
    # suavização leve de serrilhado em regiões planas
    flat = (1 - edge)[..., None]
    rgb = rgb * (1 - flat * 0.25) + gaussian(rgb, 0.7) * flat * 0.25
    up[..., :3] = np.clip(rgb, 0, 1)
    return up


def denoise(arr, strength=50):
    """Redução de ruído por médias não locais (OpenCV) ou filtro de bordas."""
    from . import cvx
    out = cvx.denoise_nlm(arr[..., :3], strength)
    if out is None:
        from .adjustments import apply
        return apply(arr, {"denoise": strength}, with_geometry=False)
    res = arr.copy()
    res[..., :3] = out
    return res


# ---------------------------------------------------------------- cores
def palette(arr, n=6):
    """Cores dominantes (k-médias), ordenadas por presença. Retorna [(r,g,b,peso)]."""
    small = resize(arr, 80, 80 * arr.shape[0] / max(arr.shape[1], 1), "bilinear")
    px = small[..., :3][small[..., 3] > 0.5]
    if len(px) < n:
        return []
    rng = make_rng(0)
    cent = px[rng.choice(len(px), n, replace=False)]
    for _ in range(12):
        d = ((px[:, None] - cent[None]) ** 2).sum(-1)
        lab = d.argmin(1)
        for i in range(n):
            sel = px[lab == i]
            if len(sel):
                cent[i] = sel.mean(0)
    counts = np.bincount(lab, minlength=n) / float(len(px))
    order = np.argsort(-counts)
    return [(float(cent[i][0]), float(cent[i][1]), float(cent[i][2]), float(counts[i])) for i in order]


def auto_straighten_angle(arr):
    """Estima o ângulo do horizonte (graus) por gradientes dominantes."""
    g = luminance(resize(arr, 400, 400 * arr.shape[0] / max(arr.shape[1], 1))[..., :3])
    gy, gx = np.gradient(g)
    mag = np.hypot(gx, gy)
    sel = mag > np.percentile(mag, 92)
    ang = np.degrees(np.arctan2(gy[sel], gx[sel]))
    # linhas quase horizontais têm gradiente quase vertical (±90°)
    a = ((ang + 180) % 180) - 90
    near = a[np.abs(a) < 12]
    if len(near) < 30:
        return 0.0
    hist, edges = np.histogram(near, bins=48, range=(-12, 12))
    i = hist.argmax()
    return float(-(edges[i] + edges[i + 1]) / 2)
