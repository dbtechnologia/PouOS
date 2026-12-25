"""Camada de aceleração: usa o OpenCV (e OpenCL na GPU, quando houver) com
alternativas em numpy/Pillow, para que tudo funcione em qualquer máquina.
"""
import numpy as np

try:
    import cv2
    HAVE_CV = True
    HAVE_CONTRIB = hasattr(cv2, "xphoto") and hasattr(cv2, "ximgproc")
except Exception:  # pragma: no cover - depende do sistema
    cv2 = None
    HAVE_CV = False
    HAVE_CONTRIB = False


def u8(arr):
    return np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8)


def f32(arr_u8):
    return arr_u8.astype(np.float32) / 255.0


def _box_np(x, r):
    """Média em janela (2r+1)² via soma acumulada (sem OpenCV)."""
    pad = [(r + 1, r)] + [(r + 1, r)] + [(0, 0)] * (x.ndim - 2)
    c = np.pad(x, pad, mode="edge").cumsum(0).cumsum(1)
    k = 2 * r + 1
    s = c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]
    return s / float(k * k)


def box(x, r):
    r = int(max(1, r))
    if HAVE_CV:
        out = cv2.boxFilter(x.astype(np.float32), -1, (2 * r + 1, 2 * r + 1), borderType=cv2.BORDER_REFLECT)
        return out[..., None] if x.ndim == 3 and out.ndim == 2 else out
    return _box_np(x.astype(np.float32), r)


def gaussian(x, sigma):
    if sigma <= 0:
        return x.copy()
    if HAVE_CV and x.ndim in (2, 3) and (x.ndim == 2 or x.shape[2] <= 4):
        out = cv2.GaussianBlur(x.astype(np.float32), (0, 0), float(sigma), borderType=cv2.BORDER_REFLECT)
        return out[..., None] if x.ndim == 3 and out.ndim == 2 else out
    return None  # o chamador usa a alternativa em Pillow


def guided_filter(guide, src, r=8, eps=1e-3):
    """Filtro guiado (He et al.): suaviza 'src' respeitando as bordas de 'guide'.

    Usado para levar a máscara de recorte até o nível de fios de cabelo.
    'guide' em tons de cinza (H×W) ou RGB (usa a luminância).
    """
    I = guide if guide.ndim == 2 else (guide[..., 0] * 0.299 + guide[..., 1] * 0.587 + guide[..., 2] * 0.114)
    I = I.astype(np.float32)
    p = src.astype(np.float32)
    mI, mp = box(I, r), box(p, r)
    cov = box(I * p, r) - mI * mp
    var = box(I * I, r) - mI * mI
    a = cov / (var + eps)
    b = mp - a * mI
    return box(a, r) * I + box(b, r)


def resize(arr, w, h, method="lanczos"):
    w, h = max(1, int(round(w))), max(1, int(round(h)))
    if HAVE_CV:
        if method == "nearest":
            interp = cv2.INTER_NEAREST
        elif method == "bilinear":
            interp = cv2.INTER_LINEAR
        elif w < arr.shape[1] and h < arr.shape[0]:
            interp = cv2.INTER_AREA          # redução sem serrilhado
        elif method == "bicubic":
            interp = cv2.INTER_CUBIC
        else:
            interp = cv2.INTER_LANCZOS4
        out = cv2.resize(arr.astype(np.float32), (w, h), interpolation=interp)
        if arr.ndim == 3 and out.ndim == 2:
            out = out[..., None]
        return out
    return None


def estimate_noise(rgb):
    """Desvio do ruído (escala 0..255) pelo estimador de Immerkær."""
    g = (rgb[..., 0] * 0.299 + rgb[..., 1] * 0.587 + rgb[..., 2] * 0.114).astype(np.float32) * 255
    k = np.array([[1, -2, 1], [-2, 4, -2], [1, -2, 1]], np.float32)
    h, w = g.shape
    if HAVE_CV:
        conv = cv2.filter2D(g, -1, k)
    else:
        from scipy.ndimage import convolve  # pragma: no cover
        conv = convolve(g, k)
    return float(np.sum(np.abs(conv)) * np.sqrt(0.5 * np.pi) / (6.0 * max(1, (w - 2) * (h - 2))))


def denoise_nlm(rgb, strength):
    """Redução de ruído adaptativa (calibrada no benchmark, ver tests/benchmark.py).

    Estima o ruído da foto e combina médias não locais (preservam texturas) com
    filtro guiado (preserva bordas); em ruído muito forte, suaviza mais.
    'strength' 0..100 (50 = calibrado).
    """
    if not HAVE_CV:
        return None
    rgb = np.clip(rgb, 0, 1).astype(np.float32)
    k = 0.4 + strength / 50.0 * 0.6               # 50 → 1.0
    sig = max(1.0, estimate_noise(rgb) * 1.4 * k)
    img = u8(rgb)
    nl = f32(cv2.fastNlMeansDenoisingColored(img, None, sig * 1.2, sig * 1.2, 5, 21))
    eps = (sig * 1.5 / 255.0) ** 2
    gf = np.stack([guided_filter(rgb[..., c], rgb[..., c], 2, eps) for c in range(3)], -1)
    if sig < 12:
        out = 0.3 * nl + 0.7 * gf
    elif sig < 28:
        out = 0.6 * nl + 0.4 * gf
    else:
        out = 0.35 * nl + 0.25 * gf + 0.4 * cv2.GaussianBlur(rgb, (0, 0), 1.0)
    return np.clip(out, 0, 1).astype(np.float32)


def bilateral(rgb, d=9, sigma_color=0.1, sigma_space=7):
    if not HAVE_CV:
        return None
    return cv2.bilateralFilter(rgb.astype(np.float32), d, sigma_color, sigma_space)


def opencl_enabled():
    return HAVE_CV and cv2.ocl.useOpenCL()
