"""Remoção de objetos / reparo inteligente.

* LaMa (rede neural, máxima qualidade) quando há ONNX Runtime e o modelo;
* "shift-map" do OpenCV (preenchimento por regiões semelhantes da própria foto);
* difusão em várias escalas com textura (funciona em qualquer máquina).
O trabalho é feito só num recorte ao redor da área, para ser rápido.
"""
import numpy as np

from .. import cvx
from ..imaging import resize, gaussian_gray
from . import engine


def _bbox(mask, h, w, margin):
    ys, xs = np.nonzero(mask)
    y0, y1 = ys.min(), ys.max() + 1
    x0, x1 = xs.min(), xs.max() + 1
    m = int(max(margin, 0.6 * max(y1 - y0, x1 - x0)))
    return max(0, y0 - m), min(h, y1 + m), max(0, x0 - m), min(w, x1 + m)


def _lama(rgb, mask):
    S = engine.MODELS["lama"]["input"]
    h, w = rgb.shape[:2]
    x = resize(rgb, S, S, "bicubic")
    m = (resize(mask[..., None].astype(np.float32), S, S, "bilinear")[..., 0] > 0.3).astype(np.float32)
    out = engine.net("lama").run([np.ascontiguousarray(x.transpose(2, 0, 1)[None], dtype=np.float32),
                                  np.ascontiguousarray(m[None, None], dtype=np.float32)])
    out = np.asarray(out, np.float32)[0].transpose(1, 2, 0)
    if out.max() > 2:
        out = out / 255.0
    return np.clip(resize(np.clip(out, 0, 1), w, h, "bicubic"), 0, 1)


def _shiftmap(rgb, mask):
    cv2 = cvx.cv2
    src = cv2.cvtColor(cvx.u8(rgb), cv2.COLOR_RGB2LAB)
    dst = np.zeros_like(src)
    cv2.xphoto.inpaint(src, (255 - (mask > 0) * 255).astype(np.uint8), dst, cv2.xphoto.INPAINT_SHIFTMAP)
    return cvx.f32(cv2.cvtColor(dst, cv2.COLOR_LAB2RGB))


def method(prefer="auto"):
    if prefer in ("auto", "max") and engine.available("lama"):
        return "lama"
    if cvx.HAVE_CONTRIB:
        return "shiftmap"
    return "diffusion"


def method_label(prefer="auto"):
    return {"lama": "LaMa (IA, máxima qualidade)", "shiftmap": "preenchimento por conteúdo (OpenCV)",
            "diffusion": "difusão com textura"}[method(prefer)]


def _fill_crop(how, crop, cm):
    if how == "lama":
        return _lama(crop, cm)
    if how == "telea":
        cv2 = cvx.cv2
        r = max(3, int(min(crop.shape[:2]) / 60))
        return cvx.f32(cv2.inpaint(cvx.u8(crop), (cm > 0).astype(np.uint8) * 255, r, cv2.INPAINT_TELEA))
    ch, cw = crop.shape[:2]
    k = min(1.0, 700.0 / max(ch, cw))
    if k < 1:
        small = resize(crop, cw * k, ch * k, "lanczos")
        sm = resize(cm[..., None].astype(np.float32), cw * k, ch * k, "bilinear")[..., 0] > 0.3
        return resize(_shiftmap(small, sm), cw, ch, "bicubic")
    return _shiftmap(crop, cm)


def inpaint(arr, mask, prefer="auto", grow=True):
    """arr RGBA float; mask H×W (>0.5 = remover). Retorna nova imagem.

    Cada grupo de áreas é preenchido no seu próprio recorte (alta resolução),
    para que textos espalhados pela foto não percam detalhe.
    prefer: auto | max | shift | telea | diffusion
    """
    from .. import smart
    m = mask > 0.5
    if not m.any():
        return arr.copy()
    how = method(prefer) if prefer not in ("telea", "shift", "diffusion") else prefer
    if how == "shift":
        how = "shiftmap" if cvx.HAVE_CONTRIB else "diffusion"
    if how == "telea" and not cvx.HAVE_CV:
        how = "diffusion"
    if how == "diffusion" or not cvx.HAVE_CV:
        if how == "lama":     # sem OpenCV: um único recorte
            y0, y1, x0, x1 = _bbox(m, m.shape[0], m.shape[1], 24)
            out = arr.copy()
            crop = np.clip(arr[y0:y1, x0:x1, :3], 0, 1)
            cm = m[y0:y1, x0:x1]
            soft = np.clip(gaussian_gray(cm.astype(np.float32), 1.5) * 1.4, 0, 1)[..., None]
            out[y0:y1, x0:x1, :3] = np.clip(_lama(crop, cm) * soft + crop * (1 - soft), 0, 1)
            return out
        return smart.repair_diffusion(arr, mask)
    cv2 = cvx.cv2
    h, w = m.shape
    if grow:      # cobre sombras, contornos e serrilhado do objeto
        r = max(2, int(max(h, w) / 500))
        m = cv2.dilate(m.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))) > 0
    # agrupa áreas próximas e processa cada grupo separadamente
    gap = max(8, int(max(h, w) / 30))
    joined = cv2.dilate(m.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_RECT, (gap, gap)))
    n, labels, stats, _c = cv2.connectedComponentsWithStats(joined, connectivity=8)
    out = arr.copy()
    for i in range(1, n):
        x, y, bw, bh = stats[i, 0], stats[i, 1], stats[i, 2], stats[i, 3]
        region = (labels[y:y + bh, x:x + bw] == i) & m[y:y + bh, x:x + bw]
        if not region.any():
            continue
        full = np.zeros_like(m)
        full[y:y + bh, x:x + bw] = region
        y0, y1, x0, x1 = _bbox(full, h, w, 24)
        crop = np.clip(out[y0:y1, x0:x1, :3], 0, 1)
        cm = full[y0:y1, x0:x1]
        filled = _fill_crop(how, crop, cm)
        soft = np.clip(gaussian_gray(cm.astype(np.float32), 1.5) * 1.4, 0, 1)[..., None]
        out[y0:y1, x0:x1, :3] = np.clip(filled * soft + crop * (1 - soft), 0, 1)
    return out
