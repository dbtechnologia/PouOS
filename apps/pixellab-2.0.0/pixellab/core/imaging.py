"""Conversões entre numpy, Pillow e (opcionalmente) QImage.

Convenção interna: imagens são arrays float32 (H, W, 4) RGBA no intervalo 0..1.
"""
import numpy as np
from PIL import Image, ImageFilter


def pil_to_np(img):
    img = img.convert("RGBA")
    return np.asarray(img, dtype=np.float32) / 255.0


def np_to_pil(arr):
    a = np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8)
    if a.shape[2] == 3:
        return Image.fromarray(a, "RGB")
    return Image.fromarray(a, "RGBA")


def to_u8(arr):
    return np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8)


def load_image(path):
    """Abre qualquer formato compatível (ver formats.py) como PIL RGBA em sRGB."""
    from . import formats
    return formats.load(path)


def save_image(arr_or_pil, path, quality=92, bits=8, exif=None, layers=None):
    """Salva em qualquer formato compatível (perfil sRGB embutido, EXIF preservado)."""
    from . import formats
    formats.save(arr_or_pil, path, quality, bits, exif, layers)


def gaussian(arr, radius):
    """Desfoque gaussiano em array float RGBA/RGB (OpenCV quando houver, senão Pillow)."""
    if radius <= 0:
        return arr.copy()
    from . import cvx
    out = cvx.gaussian(arr, radius)
    if out is not None:
        return out
    chans = []
    for c in range(arr.shape[2]):
        im = Image.fromarray(to_u8(arr[..., c]), "L").filter(ImageFilter.GaussianBlur(radius))
        chans.append(np.asarray(im, dtype=np.float32) / 255.0)
    return np.stack(chans, axis=2)


def gaussian_gray(gray, radius):
    if radius <= 0:
        return gray.copy()
    from . import cvx
    out = cvx.gaussian(gray, radius)
    if out is not None:
        return out
    # usa float via modo "F" para manter precisão
    im = Image.fromarray(gray.astype(np.float32), "F")
    # GaussianBlur não suporta "F" em todas as versões; usamos box blur em 3 passadas
    try:
        out = im.filter(ImageFilter.GaussianBlur(radius))
        return np.asarray(out, dtype=np.float32)
    except Exception:
        u = Image.fromarray(to_u8(gray), "L").filter(ImageFilter.GaussianBlur(radius))
        return np.asarray(u, dtype=np.float32) / 255.0


def luminance(rgb):
    return rgb[..., 0] * 0.2126 + rgb[..., 1] * 0.7152 + rgb[..., 2] * 0.0722


def rgb_to_hsv(rgb):
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx = np.maximum(np.maximum(r, g), b)
    mn = np.minimum(np.minimum(r, g), b)
    d = mx - mn
    h = np.zeros_like(mx)
    safe = d > 1e-6
    rc = np.where(safe, (mx - r) / np.where(safe, d, 1), 0)
    gc = np.where(safe, (mx - g) / np.where(safe, d, 1), 0)
    bc = np.where(safe, (mx - b) / np.where(safe, d, 1), 0)
    h = np.where(r == mx, bc - gc, h)
    h = np.where(g == mx, 2.0 + rc - bc, h)
    h = np.where(b == mx, 4.0 + gc - rc, h)
    h = np.where(safe, (h / 6.0) % 1.0, 0.0)
    s = np.where(mx > 1e-6, d / np.where(mx > 1e-6, mx, 1), 0.0)
    return np.stack([h, s, mx], axis=-1)


def hsv_to_rgb(hsv):
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    i = np.floor(h * 6.0).astype(np.int32) % 6
    f = h * 6.0 - np.floor(h * 6.0)
    p = v * (1 - s)
    q = v * (1 - s * f)
    t = v * (1 - s * (1 - f))
    conds = [i == k for k in range(6)]
    r = np.select(conds, [v, q, p, p, t, v])
    g = np.select(conds, [t, v, v, q, p, p])
    b = np.select(conds, [p, p, t, v, v, q])
    return np.stack([r, g, b], axis=-1)


def resize(arr, w, h, method="lanczos"):
    from . import cvx
    out = cvx.resize(arr, w, h, method)
    if out is not None:
        return np.clip(out, 0, 1) if method in ("lanczos", "bicubic") else out
    m = {"lanczos": Image.LANCZOS, "nearest": Image.NEAREST,
         "bilinear": Image.BILINEAR, "bicubic": Image.BICUBIC}[method]
    return pil_to_np(np_to_pil(arr).resize((max(1, int(w)), max(1, int(h))), m))


def fit_preview(arr, max_side=1400):
    h, w = arr.shape[:2]
    s = max(h, w)
    if s <= max_side:
        return arr
    k = max_side / float(s)
    return resize(arr, w * k, h * k, "bilinear")


def composite_over(top, bottom, opacity=1.0, mode="normal"):
    """Composição de 'top' sobre 'bottom' (ambos RGBA float) com modo de mesclagem."""
    ta = top[..., 3:4] * opacity
    tc = top[..., :3]
    bc = bottom[..., :3]
    ba = bottom[..., 3:4]
    if mode == "multiply":
        blend = tc * bc
    elif mode == "screen":
        blend = 1 - (1 - tc) * (1 - bc)
    elif mode == "overlay":
        blend = np.where(bc < 0.5, 2 * tc * bc, 1 - 2 * (1 - tc) * (1 - bc))
    elif mode == "soft_light":
        blend = (1 - 2 * tc) * bc * bc + 2 * tc * bc
    elif mode == "darken":
        blend = np.minimum(tc, bc)
    elif mode == "lighten":
        blend = np.maximum(tc, bc)
    elif mode == "difference":
        blend = np.abs(tc - bc)
    elif mode == "color_dodge":
        blend = np.clip(bc / np.maximum(1e-4, 1 - tc), 0, 1)
    elif mode == "color_burn":
        blend = 1 - np.clip((1 - bc) / np.maximum(1e-4, tc), 0, 1)
    else:
        blend = tc
    # onde o fundo é transparente, a cor da camada de cima vale sozinha
    mixed = blend * ba + tc * (1 - ba)
    out_a = ta + ba * (1 - ta)
    out_c = (mixed * ta + bc * ba * (1 - ta)) / np.maximum(out_a, 1e-6)
    return np.concatenate([out_c, out_a], axis=2)


BLEND_MODES = [
    ("normal", "Normal"), ("multiply", "Multiplicar"), ("screen", "Tela"),
    ("overlay", "Sobrepor"), ("soft_light", "Luz suave"), ("darken", "Escurecer"),
    ("lighten", "Clarear"), ("difference", "Diferença"),
    ("color_dodge", "Subexposição de cor"), ("color_burn", "Superexposição de cor"),
]


# ---- números aleatórios (compatível com numpy antigo do Debian 10 / Ubuntu 18.04)
class _LegacyRNG(np.random.RandomState):
    def random(self, size=None):
        return self.random_sample(size)

    def integers(self, low, high=None, size=None):
        return self.randint(low, high, size)


def make_rng(seed):
    if hasattr(np.random, "default_rng"):
        return np.random.default_rng(seed)
    return _LegacyRNG(int(seed) % (2 ** 32))


# ---- QImage (apenas quando a interface estiver presente) ----
def np_to_qimage(arr):
    from PyQt5.QtGui import QImage
    u = to_u8(arr)
    if u.shape[2] == 3:
        u = np.concatenate([u, np.full(u.shape[:2] + (1,), 255, np.uint8)], axis=2)
    h, w = u.shape[:2]
    buf = np.ascontiguousarray(u)
    img = QImage(buf.data, w, h, 4 * w, QImage.Format_RGBA8888)
    return img.copy()


def qimage_to_np(qimg):
    from PyQt5.QtGui import QImage
    img = qimg.convertToFormat(QImage.Format_RGBA8888)
    w, h = img.width(), img.height()
    ptr = img.constBits()
    ptr.setsize(img.byteCount())
    a = np.frombuffer(ptr, np.uint8).reshape(h, img.bytesPerLine())[:, :w * 4]
    return a.reshape(h, w, 4).astype(np.float32) / 255.0
