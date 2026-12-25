"""Super resolução com Real-ESRGAN, processada em blocos (cabe em 32 bits)."""
import numpy as np

from ..imaging import resize, luminance, gaussian, gaussian_gray
from . import engine


def _classic(arr, factor):
    """Lanczos + nitidez adaptativa (sem modelo)."""
    h, w = arr.shape[:2]
    up = resize(arr, w * factor, h * factor, "lanczos")
    rgb = up[..., :3]
    lum = luminance(rgb)
    detail = lum - gaussian_gray(lum, 1.0 * factor)
    edge = np.clip(np.abs(detail) * 10, 0, 1)
    rgb = rgb + (rgb - gaussian(rgb, 0.8 * factor)) * (0.6 + 0.6 * edge[..., None])
    up[..., :3] = np.clip(rgb, 0, 1)
    return up


def upscale(arr, factor=2, progress=None, cancelled=None):
    """Amplia 2× ou 4×. Usa o modelo quando instalado; senão, método clássico."""
    if not engine.available("realesrgan"):
        return _classic(arr, factor)
    net = engine.net("realesrgan")
    T = engine.MODELS["realesrgan"]["input"]      # bloco de entrada (128 px)
    pad = 12                                         # sobreposição para não haver emendas
    h, w = arr.shape[:2]
    rgb = np.clip(arr[..., :3], 0, 1).astype(np.float32)
    out = np.zeros((h * 4, w * 4, 3), np.float32)
    step = T - 2 * pad
    ys = list(range(0, h, step))
    xs = list(range(0, w, step))
    total = len(ys) * len(xs)
    done = 0
    padded = np.pad(rgb, ((pad, T), (pad, T), (0, 0)), mode="reflect")
    for y in ys:
        for x in xs:
            if cancelled and cancelled():
                raise RuntimeError("cancelado")
            tile = padded[y:y + T, x:x + T]
            if tile.shape[0] < T or tile.shape[1] < T:
                tile = np.pad(tile, ((0, T - tile.shape[0]), (0, T - tile.shape[1]), (0, 0)), mode="edge")
            blob = np.ascontiguousarray(tile.transpose(2, 0, 1)[None])
            res = np.asarray(net.run([blob]), np.float32)[0].transpose(1, 2, 0)
            core = res[pad * 4:(T - pad) * 4, pad * 4:(T - pad) * 4]
            oy, ox = y * 4, x * 4
            hh = min(core.shape[0], h * 4 - oy)
            ww = min(core.shape[1], w * 4 - ox)
            if hh > 0 and ww > 0:
                out[oy:oy + hh, ox:ox + ww] = core[:hh, :ww]
            done += 1
            if progress:
                progress(done, total)
    out = np.clip(out, 0, 1)
    if factor != 4:
        out = resize(out, w * factor, h * factor, "lanczos")
    alpha = resize(arr[..., 3:4], w * factor, h * factor, "lanczos")
    if alpha.ndim == 2:
        alpha = alpha[..., None]
    return np.concatenate([np.clip(out, 0, 1), np.clip(alpha, 0, 1)], 2).astype(np.float32)


def model_in_use():
    if engine.available("realesrgan"):
        return "Real-ESRGAN via " + ("ONNX Runtime" if engine.have_ort() else "OpenCV")
    return "Lanczos com nitidez adaptativa (sem modelo)"
