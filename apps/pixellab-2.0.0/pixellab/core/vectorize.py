"""Vetorização: converte imagens (fotos, desenhos, criações) em SVG com curvas.

Modos:
* "color"   — quantiza as cores (k-médias) e traça cada região como formas
              empilhadas, sem frestas, com curvas de Bézier suaves;
* "bw"      — traço em preto e branco (estilo Potrace) para logotipos e desenhos;
* "poster"  — poucas cores e formas simplificadas, ótimo para ilustrações.
"""
import math

import numpy as np

from . import cvx
from .imaging import resize, luminance

cv2 = cvx.cv2


class VectorResult:
    def __init__(self, width, height, layers, background=None):
        self.width, self.height = width, height
        self.layers = layers              # [(cor_hex, [contornos (N×2 float)], [nível hierárquico])]
        self.background = background

    @property
    def shape_count(self):
        return sum(len(c) for _col, c, _h in self.layers)

    def to_svg(self, smooth=True, precision=1):
        fmt = "%." + str(precision) + "f"
        out = ['<?xml version="1.0" encoding="UTF-8"?>',
               '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
               % (self.width, self.height, self.width, self.height),
               '<!-- Vetorizado com PixelLab -->']
        if self.background:
            out.append('<rect width="100%%" height="100%%" fill="%s"/>' % self.background)
        for color, contours, _holes in self.layers:
            d = " ".join(_path(c, smooth, fmt) for c in contours)
            if d:
                out.append('<path fill="%s" fill-rule="evenodd" d="%s"/>' % (color, d))
        out.append("</svg>")
        return "\n".join(out)

    def rasterize(self, scale=1.0):
        """Desenha o resultado vetorial em pixels (pré-visualização)."""
        w, h = max(1, int(self.width * scale)), max(1, int(self.height * scale))
        img = np.zeros((h, w, 4), np.uint8)
        if self.background:
            img[..., :3] = _rgb(self.background)
            img[..., 3] = 255
        if not cvx.HAVE_CV:
            from PIL import Image, ImageDraw
            im = Image.fromarray(img, "RGBA")
            dr = ImageDraw.Draw(im)
            for color, contours, holes in self.layers:
                for c, hole in zip(contours, holes):
                    pts = [tuple(p * scale) for p in c]
                    if len(pts) > 2:
                        dr.polygon(pts, fill=(0, 0, 0, 0) if hole else tuple(_rgb(color)) + (255,))
            return np.asarray(im, np.uint8).copy()
        for color, contours, holes in self.layers:
            layer = np.zeros((h, w), np.uint8)
            polys = [np.round(c * scale).astype(np.int32).reshape(-1, 1, 2) for c in contours]
            outer = [p for p, hole in zip(polys, holes) if not hole]
            inner = [p for p, hole in zip(polys, holes) if hole]
            cv2.fillPoly(layer, outer, 255, lineType=cv2.LINE_AA)
            if inner:
                cv2.fillPoly(layer, inner, 0, lineType=cv2.LINE_AA)
            a = layer.astype(np.float32)[..., None] / 255.0
            img[..., :3] = (img[..., :3] * (1 - a) + np.array(_rgb(color), np.float32) * a).astype(np.uint8)
            img[..., 3] = np.maximum(img[..., 3], layer)
        return img


def _rgb(hexs):
    hexs = hexs.lstrip("#")
    return [int(hexs[i:i + 2], 16) for i in (0, 2, 4)]


def _hex(rgb):
    return "#%02x%02x%02x" % tuple(int(max(0, min(255, round(v)))) for v in rgb)


def _path(c, smooth, fmt):
    n = len(c)
    if n < 3:
        return ""
    if not smooth or n < 4:
        return "M" + " L".join("%s %s" % (fmt % x, fmt % y) for x, y in c) + "Z"
    # Bézier quadráticas pelos pontos médios; cantos agudos permanecem retos
    parts = []
    mids = (c + np.roll(c, -1, 0)) / 2.0
    parts.append("M%s %s" % (fmt % mids[-1][0], fmt % mids[-1][1]))
    for i in range(n):
        p0, p1, p2 = c[i - 1], c[i], c[(i + 1) % n]
        v1, v2 = p0 - p1, p2 - p1
        cosang = np.dot(v1, v2) / max(np.linalg.norm(v1) * np.linalg.norm(v2), 1e-6)
        if cosang > 0.5:      # ângulo menor que ~60°: canto vivo
            parts.append("L%s %s L%s %s" % (fmt % p1[0], fmt % p1[1], fmt % mids[i][0], fmt % mids[i][1]))
        else:
            parts.append("Q%s %s %s %s" % (fmt % p1[0], fmt % p1[1], fmt % mids[i][0], fmt % mids[i][1]))
    return "".join(parts) + "Z"


def _quantize(rgb, valid, k, seed=1):
    px = rgb[valid].reshape(-1, 3).astype(np.float32)
    if len(px) == 0:
        return np.zeros(rgb.shape[:2], np.int32) - 1, np.zeros((0, 3), np.float32)
    k = max(1, min(k, len(px)))
    sample = px[np.random.RandomState(seed).choice(len(px), min(len(px), 60000), replace=False)]
    if cvx.HAVE_CV:
        crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.2)
        _c, _l, centers = cv2.kmeans(sample, k, None, crit, 3, cv2.KMEANS_PP_CENTERS)
    else:
        centers = sample[np.random.RandomState(seed).choice(len(sample), k, replace=False)]
        for _ in range(15):
            lab = ((sample[:, None] - centers[None]) ** 2).sum(-1).argmin(1)
            for i in range(k):
                sel = sample[lab == i]
                if len(sel):
                    centers[i] = sel.mean(0)
    flat = rgb.reshape(-1, 3).astype(np.float32)
    labels = np.empty(len(flat), np.int32)
    for s in range(0, len(flat), 200000):     # em blocos para economizar memória (32 bits)
        d = ((flat[s:s + 200000, None] - centers[None]) ** 2).sum(-1)
        labels[s:s + 200000] = d.argmin(1)
    labels = labels.reshape(rgb.shape[:2])
    labels[~valid] = -1
    return labels, centers


def _merge_specks(labels, valid, min_area):
    """Funde manchas menores que min_area à cor vizinha mais próxima: nenhuma fresta no vetor."""
    if not cvx.HAVE_CV or labels.max() < 0:
        return labels
    small = np.zeros(labels.shape, bool)
    for i in range(int(labels.max()) + 1):
        m = (labels == i).astype(np.uint8)
        if not m.any():
            continue
        n, cc, stats, _c = cv2.connectedComponentsWithStats(m, connectivity=4)
        tiny = stats[:, cv2.CC_STAT_AREA] < min_area
        tiny[0] = False
        if tiny.any():
            small |= tiny[cc]
    keep = valid & ~small
    if not small.any() or not keep.any():
        return labels
    _d, idx = cv2.distanceTransformWithLabels((~keep).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    lut = np.concatenate([[-1], labels[keep]]).astype(np.int32)
    out = labels.copy()
    fix = small & valid
    out[fix] = lut[idx[fix]]
    return out


def _contours(mask, epsilon, min_area):
    """Contornos externos e furos de uma máscara binária (uint8)."""
    if not cvx.HAVE_CV:
        return _runs(mask)
    found = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    cs, hier = found[-2], found[-1]
    out, holes = [], []
    if hier is None:
        return out, holes
    for c, h in zip(cs, hier[0]):
        if abs(cv2.contourArea(c)) < min_area:
            continue
        ap = cv2.approxPolyDP(c, epsilon, True).reshape(-1, 2).astype(np.float32)
        if len(ap) >= 3:
            out.append(ap + 0.5)
            holes.append(h[3] >= 0)
    return out, holes


def _runs(mask):
    """Alternativa sem OpenCV: retângulos por linhas (fiel para arte em pixels)."""
    out, holes = [], []
    for y in range(mask.shape[0]):
        row = mask[y] > 0
        if not row.any():
            continue
        d = np.diff(np.concatenate([[0], row.astype(np.int8), [0]]))
        for x0, x1 in zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]):
            out.append(np.array([[x0, y], [x1, y], [x1, y + 1], [x0, y + 1]], np.float32))
            holes.append(False)
    return out, holes


def vectorize(arr, mode="color", colors=16, detail=60, min_area=None, smooth=True, max_side=1600):
    """arr: RGBA float. Retorna VectorResult (no tamanho original da imagem)."""
    H, W = arr.shape[:2]
    k = min(1.0, float(max_side) / max(H, W))
    work = resize(arr, W * k, H * k, "lanczos") if k < 1 else arr
    h, w = work.shape[:2]
    rgb = np.clip(work[..., :3], 0, 1)
    valid = work[..., 3] > 0.5
    eps = 0.3 + (100 - detail) / 100.0 * 2.7             # tolerância da simplificação (px)
    min_area = min_area if min_area is not None else max(2.0, (100 - detail) / 100.0 * 40) * (w * h) / 1e6 * 4 + 4
    layers = []
    background = None
    if mode == "bw":
        g = luminance(rgb)
        if cvx.HAVE_CV:
            g8 = cvx.u8(cvx.gaussian(g, 0.8))
            _t, bw = cv2.threshold(g8, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        else:
            bw = ((g < g[valid].mean() if valid.any() else 0.5) * 255).astype(np.uint8)
        bw[~valid] = 0
        if cvx.HAVE_CV:
            bw = cv2.morphologyEx(bw, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
        cs, hs = _contours(bw, eps, min_area)
        layers.append(("#111111", cs, hs))
        background = "#ffffff" if valid.all() else None
    else:
        if mode == "poster":
            colors = min(colors, 8)
            if cvx.HAVE_CV:
                rgb = cvx.f32(cv2.pyrMeanShiftFiltering(cvx.u8(rgb), 10, 28))
        elif cvx.HAVE_CV:
            rgb = cvx.f32(cv2.bilateralFilter(cvx.u8(rgb), 7, 40, 7))   # tira ruído sem borrar bordas
        if cvx.HAVE_CV:   # agrupa as cores num espaço perceptual (LAB): degradês e tons de pele mais fiéis
            lab = cv2.cvtColor(rgb.astype(np.float32), cv2.COLOR_RGB2LAB)
            labels, centers_lab = _quantize(lab, valid, colors)
            if len(centers_lab) == 0:
                return VectorResult(W, H, [], None)
            centers = cv2.cvtColor(centers_lab.reshape(-1, 1, 3).astype(np.float32), cv2.COLOR_LAB2RGB).reshape(-1, 3)
        else:
            labels, centers = _quantize(rgb, valid, colors)
        if len(centers) == 0:
            return VectorResult(W, H, [], None)
        labels = _merge_specks(labels, valid, min_area)
        areas = [(labels == i).sum() for i in range(len(centers))]
        order = np.argsort(areas)[::-1]
        if valid.all():
            background = _hex(centers[order[0]] * 255)
            order = order[1:]
        if cvx.HAVE_CV:
            kern = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        for i in order:
            m = (labels == i).astype(np.uint8) * 255
            if cvx.HAVE_CV:
                m = cv2.dilate(m, kern)      # leve sobreposição: sem frestas entre as formas
            cs, hs = _contours(m, eps, min_area * 0.5)
            if cs:
                layers.append((_hex(centers[i] * 255), cs, hs))
    if k < 1:
        layers = [(c, [p / k for p in cs], hs) for c, cs, hs in layers]
    return VectorResult(W, H, layers, background)


def svg_of(arr, **kw):
    smooth = kw.pop("smooth", True)
    return vectorize(arr, smooth=smooth, **kw).to_svg(smooth)
