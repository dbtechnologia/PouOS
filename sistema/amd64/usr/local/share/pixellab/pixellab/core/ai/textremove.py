"""Remoção de textos e logomarcas com preenchimento natural.

Etapas:
1. Classifica a imagem (foto, gráfico/ilustração, documento/captura de tela)
   para escolher os parâmetros ideais de cada tipo.
2. Detecta textos com a rede PP-OCRv3 (em blocos de alta resolução para letras
   pequenas + uma passada global para letras grandes).
3. Monta uma máscara justa sobre as letras (não só retângulos), incluindo
   contorno, sombra e serrilhado.
4. Detecta marcas gráficas (símbolos de logomarcas) ao lado dos textos e em
   cantos da imagem.
5. Preenche cada área com a técnica certa para o fundo: LaMa (IA) em fotos e
   texturas, preenchimento suave em fundos lisos; e faz uma segunda passada
   para apagar restos.
"""
import numpy as np

from .. import cvx
from ..imaging import resize, luminance
from . import engine, inpaint

cv2 = cvx.cv2

MEAN = np.array([0.485, 0.456, 0.406], np.float32)
STD = np.array([0.229, 0.224, 0.225], np.float32)

# parâmetros calibrados por tipo de imagem (ver tests/calibrate.py)
PROFILES = {
    "photo":    {"side": 960, "tile": 960, "thr": 0.30, "box_thr": 0.55, "expand": 3, "fill": "auto"},
    "graphic":  {"side": 1280, "tile": 1024, "thr": 0.28, "box_thr": 0.50, "expand": 2, "fill": "smart"},
    "document": {"side": 1536, "tile": 1024, "thr": 0.25, "box_thr": 0.45, "expand": 2, "fill": "telea"},
}
TYPE_NAMES = {"photo": "Foto", "graphic": "Gráfico / ilustração", "document": "Documento / captura de tela"}


def available():
    return engine.available("textdet")


def classify(arr):
    """Heurística rápida do tipo de imagem."""
    rgb = np.clip(arr[..., :3], 0, 1)
    small = resize(rgb, 256, 256 * rgb.shape[0] / max(rgb.shape[1], 1), "bilinear")
    q = (small * 15).astype(np.int32)
    keys = q[..., 0] * 256 + q[..., 1] * 16 + q[..., 2]
    vals, counts = np.unique(keys, return_counts=True)
    top = np.sort(counts)[::-1]
    dominant = top[0] / float(keys.size)
    few_colors = top[:12].sum() / float(keys.size)
    sat = (small.max(2) - small.min(2)).mean()
    g = luminance(small)
    edges = np.abs(np.diff(g, axis=1)).mean() + np.abs(np.diff(g, axis=0)).mean()
    if dominant > 0.45 and sat < 0.18:
        return "document"
    if few_colors > 0.80:
        return "graphic"
    return "photo"


def _run(rgb, side):
    h, w = rgb.shape[:2]
    k = min(1.0, float(side) / max(h, w))
    nw = max(32, int(round(w * k / 32.0)) * 32)
    nh = max(32, int(round(h * k / 32.0)) * 32)
    x = resize(rgb, nw, nh, "bilinear")
    x = (x - MEAN) / STD
    blob = np.ascontiguousarray(x.transpose(2, 0, 1)[None], dtype=np.float32)
    prob = np.asarray(engine.net("textdet").run([blob]), np.float32)
    prob = prob.reshape(prob.shape[-2], prob.shape[-1])
    return np.clip(resize(prob[..., None], w, h, "bilinear")[..., 0], 0, 1)


def probability(arr, side=960, tile=960):
    """Mapa de probabilidade de texto (H×W). Combina passada global e blocos."""
    rgb = np.clip(arr[..., :3], 0, 1).astype(np.float32)
    h, w = rgb.shape[:2]
    prob = _run(rgb, side)
    if max(h, w) > side * 1.25:            # letras pequenas em fotos grandes: blocos em resolução total
        ov = tile // 8
        step = tile - ov
        for y in range(0, max(1, h - ov), step):
            for x in range(0, max(1, w - ov), step):
                y1, x1 = min(h, y + tile), min(w, x + tile)
                y0, x0 = max(0, y1 - tile), max(0, x1 - tile)
                p = _run(rgb[y0:y1, x0:x1], tile)
                prob[y0:y1, x0:x1] = np.maximum(prob[y0:y1, x0:x1], p)
    return prob


def boxes_from(prob, thr, box_thr, min_h=5):
    """Componentes de texto: [(x, y, w, h, score, rect_rotacionado)]."""
    b = (prob > thr).astype(np.uint8)
    n, labels, stats, _c = cv2.connectedComponentsWithStats(b, connectivity=8)
    out = []
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        if min(w, h) < min_h * 0.5 or area < min_h * min_h * 0.6:
            continue
        comp = labels[y:y + h, x:x + w] == i
        score = float(prob[y:y + h, x:x + w][comp].mean())
        if score < box_thr:
            continue
        pts = np.column_stack(np.nonzero(comp))[:, ::-1] + [x, y]
        rect = cv2.minAreaRect(pts.astype(np.float32))
        out.append((int(x), int(y), int(w), int(h), score, rect))
    return out


def _text_colors(rgb, prob, thr, x, y, w, h, bgc):
    """Cores do texto (preenchimento e contorno), estimadas nos pixels que o detector marcou."""
    sel = prob[y:y + h, x:x + w] > thr
    px = rgb[y:y + h, x:x + w][sel].astype(np.float32)
    if len(px) < 12:
        return []
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 0.005)
    k = 3 if len(px) > 60 else 2
    cv2.setRNGSeed(12345)                      # resultado determinístico
    _c, lab, cen = cv2.kmeans(px, k, None, crit, 3, cv2.KMEANS_PP_CENTERS)
    counts = np.bincount(lab.ravel(), minlength=k) / float(len(px))
    lab = lab.ravel()
    for i in range(k):    # cor "pura": metade dos pixels do grupo mais distante do fundo (sem serrilhado)
        pts = px[lab == i]
        if len(pts) > 4:
            dd = np.sqrt(((pts - bgc) ** 2).sum(-1))
            cen[i] = np.median(pts[dd >= np.median(dd)], 0)
    dist = np.sqrt(((cen - bgc) ** 2).sum(-1))
    # a cor do texto é a que mais se destaca do fundo, ponderada pela presença
    order = np.argsort(-(counts * dist))
    return [(cen[i], counts[i]) for i in order if dist[i] > 0.18 and counts[i] > 0.08]


def glyph_mask(arr, prob, boxes, thr, expand=3, mode="glyph", unclip=2.0):
    """Máscara precisa: letras + contorno/sombra/serrilhado, ou caixas inteiras."""
    rgb = np.clip(arr[..., :3], 0, 1).astype(np.float32)
    H, W = prob.shape
    mask = np.zeros((H, W), np.uint8)
    for (x, y, w, h, score, rect) in boxes:
        (cx, cy), (rw, rh), ang = rect
        # "unclip" do DB: a região do detector é encolhida; expande pela razão área/perímetro
        d = rw * rh * unclip / max(2.0 * (rw + rh), 1.0) + 2
        rect2 = ((cx, cy), (rw + 2 * d, rh + 2 * d), ang)
        poly = cv2.boxPoints(rect2).astype(np.int32)
        if mode == "box":
            cv2.fillPoly(mask, [poly], 255)
            continue
        bx, by, bw, bh = cv2.boundingRect(poly)
        bx, by = max(0, bx), max(0, by)
        bw, bh = min(W - bx, bw), min(H - by, bh)
        if bw < 2 or bh < 2:
            continue
        region = np.zeros((bh, bw), np.uint8)
        cv2.fillPoly(region, [poly - [bx, by]], 255)
        crop = rgb[by:by + bh, bx:bx + bw]
        k5 = np.ones((5, 5), np.uint8)
        ring = cv2.dilate(region, k5) - cv2.erode(region, k5)
        ring_px = crop[ring > 0]
        if len(ring_px) < 8:
            cv2.fillPoly(mask, [poly], 255)
            continue
        bg = np.median(ring_px, 0)
        inside = region > 0
        diff = np.sqrt(((crop - bg) ** 2).sum(-1))
        d8 = np.clip(diff * 255 * 2, 0, 255).astype(np.uint8)
        vals = d8[inside]
        g = np.zeros((bh, bw), np.uint8)
        if vals.size >= 10 and vals.max() >= 25:
            t, _ = cv2.threshold(vals.reshape(-1, 1), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            g |= ((d8 > max(18, t * 0.8)) & inside).astype(np.uint8)
        # pixels com as cores do próprio texto (pega contornos e preenchimentos de cores diferentes)
        for col, share in _text_colors(rgb, prob, thr, x, y, w, h, bg):
            g |= ((np.sqrt(((crop - col) ** 2).sum(-1)) < 0.13) & inside).astype(np.uint8)
        g |= ((prob[by:by + bh, bx:bx + bw] > thr) & inside).astype(np.uint8)
        g *= 255
        # fecha falhas entre traços e contorno
        kc = max(3, int(min(rw, rh) * 0.25) | 1)
        g = cv2.morphologyEx(g, cv2.MORPH_CLOSE, np.ones((kc, kc), np.uint8)) & region
        frac = (g > 0).sum() / float(max(1, inside.sum()))
        if frac > 0.8 or frac < 0.04:      # fundo texturizado/ambíguo: usa a área inteira do texto
            g = region
        mask[by:by + bh, bx:bx + bw] = np.maximum(mask[by:by + bh, bx:bx + bw], g)
    if expand > 0:
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * expand + 1, 2 * expand + 1))
        mask = cv2.dilate(mask, k)
    return mask.astype(np.float32) / 255.0


def logo_mask(arr, boxes, sensitivity=50, corners=True, glyph=None, prob=None, thr=0.3):
    """Marcas gráficas: símbolos colados aos textos e logos isolados nos cantos."""
    rgb = np.clip(arr[..., :3], 0, 1).astype(np.float32)
    H, W = rgb.shape[:2]
    out = np.zeros((H, W), np.uint8)
    tol = 0.22 - sensitivity / 100.0 * 0.12          # diferença mínima para o fundo

    def marks_in(x0, y0, x1, y1, min_a, max_a, near=None):
        x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
        if x1 - x0 < 8 or y1 - y0 < 8:
            return
        crop = rgb[y0:y1, x0:x1]
        border = np.concatenate([crop[0], crop[-1], crop[:, 0], crop[:, -1]], 0)
        bg = np.median(border, 0)
        flat = float(np.median(np.sqrt(((border - bg) ** 2).sum(-1))))
        if flat > 0.12:            # fundo muito texturizado: um logo não seria confiável aqui
            return
        diff = np.sqrt(((crop - bg) ** 2).sum(-1))
        m = (diff > tol + flat).astype(np.uint8)
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
        n, lab, st, _c = cv2.connectedComponentsWithStats(m, connectivity=8)
        for i in range(1, n):
            x, y, w, h, a = st[i]
            if not (min_a <= a <= max_a):
                continue
            if x == 0 or y == 0 or x + w >= x1 - x0 or y + h >= y1 - y0:
                continue           # encosta na borda da janela: faz parte da cena
            solidity = a / float(w * h)
            if solidity < 0.12:
                continue
            if near is None:        # cantos: logos são áreas de cor chapada sobre fundo calmo (não brilhos de água, folhas…)
                comp = (lab == i).astype(np.uint8)
                inner = cv2.erode(comp, np.ones((3, 3), np.uint8))
                px = crop[inner > 0] if inner.sum() > 12 else crop[comp > 0]
                ring = (cv2.dilate(comp, np.ones((11, 11), np.uint8)) > 0) & ~(cv2.dilate(comp, np.ones((3, 3), np.uint8)) > 0)
                rp = crop[ring]
                if float(px.std(0).mean()) > 0.08 or (len(rp) and float(rp.std(0).mean()) > 0.07):
                    continue
            if near is not None:
                cx, cy = x0 + x + w / 2.0, y0 + y + h / 2.0
                tx, ty, tw, th = near
                if abs(cy - (ty + th / 2.0)) > th * 1.6 or not (tx - th * 4 < cx < tx + tw + th * 4):
                    continue
            out[y0:y1, x0:x1][lab == i] = 255

    for (x, y, w, h, score, rect) in boxes:
        kh = h if w >= h else w
        th = max(6, int(kh * 2.0 + 4))          # altura real das letras (a caixa do detector é "encolhida")
        # 1) símbolos da mesma cor do texto, colados a ele (o caso mais comum em logomarcas)
        if prob is not None:
            ring = np.concatenate([rgb[max(0, y - th // 2), x:x + w], rgb[min(H - 1, y + h + th // 2), x:x + w]], 0)
            bgc = np.median(ring, 0) if len(ring) else rgb[y:y + h, x:x + w].reshape(-1, 3).mean(0)
            cols = _text_colors(rgb, prob, thr, x, y, w, h, bgc)
            if cols:
                main = cols[0][0]
                pad = int(th * 2.5)
                X0, Y0 = max(0, x - pad), max(0, y - th)
                X1, Y1 = min(W, x + w + pad), min(H, y + h + th)
                crop = rgb[Y0:Y1, X0:X1]
                ctol = 0.09 + sensitivity / 100.0 * 0.12
                bgd = np.sqrt(((crop - bgc) ** 2).sum(-1))
                cand = ((np.sqrt(((crop - main) ** 2).sum(-1)) < ctol) & (bgd > 0.14)).astype(np.uint8)
                if glyph is not None:
                    cand[glyph[Y0:Y1, X0:X1] > 0.5] = 0
                cand = cv2.morphologyEx(cand, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
                n, lab, st, _c = cv2.connectedComponentsWithStats(cand, connectivity=8)
                cy_text = y + h / 2.0
                for i in range(1, n):
                    cx0, cy0, cw_, ch_, a = st[i]
                    gx0, gy0 = X0 + cx0, Y0 + cy0
                    if not (0.25 * th <= ch_ <= 1.8 * th and cw_ <= 2.5 * th and a >= 0.06 * th * th):
                        continue
                    if abs(gy0 + ch_ / 2.0 - cy_text) > 0.6 * th:
                        continue
                    gap = max(x - (gx0 + cw_), gx0 - (x + w), 0)
                    if gap > 1.2 * th:
                        continue
                    if a / float(cw_ * ch_) < 0.3:
                        continue
                    comp = (lab == i).astype(np.uint8) * 255
                    # inclui o contorno do símbolo (pixels vizinhos bem diferentes do fundo)
                    halo = cv2.dilate(comp, np.ones((5, 5), np.uint8))
                    comp |= ((halo > 0) & (bgd > 0.2)).astype(np.uint8) * 255
                    out[Y0:Y1, X0:X1] |= comp
        # 2) símbolos de outra cor sobre fundo liso
        pad = int(th * 2.5)
        marks_in(x - pad, y - th, x + w + pad, y + h + th, th * th * 0.06, th * th * 6, near=(x, y - th // 4, w, th))
    if corners:
        cw, ch = int(W * 0.22), int(H * 0.22)
        amin, amax = W * H * 0.00015, W * H * 0.012
        for (x0, y0) in ((0, 0), (W - cw, 0), (0, H - ch), (W - cw, H - ch)):
            marks_in(x0, y0, x0 + cw, y0 + ch, amin, amax)
    if out.any():
        out = cv2.dilate(out, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    return out.astype(np.float32) / 255.0


def detect(arr, kind="auto", sensitivity=50, text=True, logos=True, corners=True, mode="glyph",
           expand=None, side=None, extra_mask=None):
    """Retorna (máscara H×W, info) sem alterar a imagem — para pré-visualizar e ajustar."""
    if not cvx.HAVE_CV:
        raise RuntimeError("A remoção automática de textos precisa do OpenCV (python3-opencv).")
    kind = classify(arr) if kind == "auto" else kind
    prof = dict(PROFILES[kind])
    s = (sensitivity - 50) / 50.0                      # −1 … +1
    thr = float(np.clip(prof["thr"] - 0.10 * s, 0.08, 0.6))
    box_thr = float(np.clip(prof["box_thr"] - 0.15 * s, 0.2, 0.85))
    expand = prof["expand"] if expand is None else int(expand)
    H, W = arr.shape[:2]
    scale_expand = max(1, int(round(expand * max(H, W) / 1600.0)))
    mask = np.zeros((H, W), np.float32)
    boxes = []
    glyph = None
    prob = None
    if text and available():
        prob = probability(arr, side or prof["side"], prof["tile"])
        boxes = boxes_from(prob, thr, box_thr, min_h=max(4, int(max(H, W) / 400)))
        glyph = glyph_mask(arr, prob, boxes, thr, 0, "glyph")
        mask = np.maximum(mask, glyph_mask(arr, prob, boxes, thr, scale_expand, mode))
    if logos:
        lm = logo_mask(arr, boxes, sensitivity, corners, glyph, prob if text and available() else None, thr)
        if lm.any() and scale_expand > 1:
            lm = cv2.dilate(lm, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * scale_expand + 1,) * 2))
        mask = np.maximum(mask, lm)
    if extra_mask is not None:
        mask = np.maximum(mask, extra_mask.astype(np.float32))
    info = {"kind": kind, "kind_name": TYPE_NAMES[kind], "texts": len(boxes), "thr": thr, "box_thr": box_thr,
            "boxes": [(b[0], b[1], b[2], b[3], round(b[4], 2)) for b in boxes], "fill": prof["fill"],
            "coverage": float((mask > 0.5).mean())}
    return mask, info


def remove(arr, mask=None, info=None, fill="auto", passes=2, **kw):
    """Remove textos/logomarcas e preenche de forma natural. Retorna (imagem, máscara, info)."""
    if mask is None:
        mask, info = detect(arr, **kw)
    info = dict(info or {})
    if not (mask > 0.5).any():
        info["removed"] = 0
        return arr.copy(), mask, info
    fill = info.get("fill", "auto") if fill == "auto" else fill
    out = _fill(arr, mask, fill)
    total = mask.copy()
    for _ in range(passes - 1):                          # segunda passada: restos de letras
        if not available():
            break
        m2, i2 = detect(out, info.get("kind", "auto"), kw.get("sensitivity", 50) + 10, True, False, False,
                        kw.get("mode", "glyph"), kw.get("expand"))
        m2 = m2 * (cv2.dilate((total > 0.5).astype(np.uint8), np.ones((25, 25), np.uint8)) > 0)
        if (m2 > 0.5).sum() < 20:
            break
        out = _fill(out, m2, fill)
        total = np.maximum(total, m2)
    info["removed"] = info.get("texts", 0)
    return out, total, info


def _tex_pref():
    """Para traços finos de texto, sem o LaMa a difusão com textura supera o shift-map
    (21,3 contra 17,5 dB de PSNR no benchmark; docs/benchmark.md)."""
    return "auto" if inpaint.method("auto") == "lama" else "diffusion"


def _fill(arr, mask, fill):
    """Escolhe a técnica de preenchimento por região conforme o fundo ao redor."""
    if fill == "telea":
        return inpaint.inpaint(arr, mask, "telea")
    if fill == "smart":
        # fundos lisos (gráficos): preenchimento suave; texturas: IA
        m = (mask > 0.5).astype(np.uint8)
        ring = cv2.dilate(m, np.ones((9, 9), np.uint8)) - m
        rgb = np.clip(arr[..., :3], 0, 1)
        flat_m = np.zeros_like(mask)
        tex_m = np.zeros_like(mask)
        n, lab, st, _c = cv2.connectedComponentsWithStats(cv2.dilate(m, np.ones((15, 15), np.uint8)), connectivity=8)
        for i in range(1, n):
            reg = lab == i
            rp = rgb[(ring > 0) & reg]
            if len(rp) and float(rp.std(0).mean()) < 0.035:
                flat_m[reg & (m > 0)] = 1
            else:
                tex_m[reg & (m > 0)] = 1
        out = arr
        if flat_m.any():
            out = inpaint.inpaint(out, flat_m, "telea")
        if tex_m.any():
            out = inpaint.inpaint(out, tex_m, _tex_pref())
        return out
    return inpaint.inpaint(arr, mask, _tex_pref())
