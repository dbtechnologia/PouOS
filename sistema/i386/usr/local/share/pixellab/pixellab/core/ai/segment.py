"""Recorte de objetos (remover fundo / selecionar objeto) com qualidade profissional.

1. Uma rede neural (IS-Net ou U²-Net-p) estima a silhueta do objeto principal.
2. O filtro guiado leva a borda até o detalhe de fios e pelos, usando a foto
   em resolução total como guia.
3. A descontaminação de cor remove o "halo" do fundo antigo nas bordas.
Sem modelo instalado, usa GrabCut (OpenCV) inicializado pela análise de cor.
"""
import numpy as np

from .. import cvx
from ..imaging import resize, luminance
from . import engine

MEANS = {"isnet": ((0.5, 0.5, 0.5), (1.0, 1.0, 1.0)),
         "u2netp": ((0.485, 0.456, 0.406), (0.229, 0.224, 0.225))}


def choose_model(quality="auto"):
    from ..hw import profile
    pref = {"max": "isnet", "fast": "u2netp"}.get(quality, profile().segment_model)
    order = [pref] + [m for m in ("isnet", "u2netp") if m != pref]
    for m in order:
        if engine.available(m):
            return m
    return None


def _predict(rgb, model):
    meta = engine.MODELS[model]
    size = meta["input"]
    h, w = rgb.shape[:2]
    x = resize(rgb, size, size, "bilinear")[..., :3]
    x = x / max(float(x.max()), 1e-6)
    mean, std = MEANS[model]
    x = (x - np.array(mean, np.float32)) / np.array(std, np.float32)
    blob = np.ascontiguousarray(x.transpose(2, 0, 1)[None], dtype=np.float32)
    pred = engine.net(model).run([blob])
    pred = np.asarray(pred, np.float32).reshape(pred.shape[-2], pred.shape[-1])
    mn, mx = float(pred.min()), float(pred.max())
    pred = (pred - mn) / max(mx - mn, 1e-6)
    return np.clip(resize(pred[..., None], w, h, "bicubic")[..., 0], 0, 1)


def _classic(rgb):
    """Alternativa sem modelo: análise de cor + GrabCut."""
    from .. import smart
    rough = smart.subject_mask_heuristic(np.concatenate([rgb, np.ones(rgb.shape[:2] + (1,), np.float32)], 2))
    if not cvx.HAVE_CV:
        return rough
    cv2 = cvx.cv2
    h, w = rgb.shape[:2]
    k = min(1.0, 640.0 / max(h, w))
    small = cv2.resize(cvx.u8(rgb), (max(1, int(w * k)), max(1, int(h * k))), interpolation=cv2.INTER_AREA)
    r = cv2.resize(rough, (small.shape[1], small.shape[0]))
    mask = np.full(r.shape, cv2.GC_PR_BGD, np.uint8)
    mask[r > 0.35] = cv2.GC_PR_FGD
    mask[r > 0.85] = cv2.GC_FGD
    mask[r < 0.05] = cv2.GC_BGD
    if (mask == cv2.GC_FGD).sum() + (mask == cv2.GC_PR_FGD).sum() < 20:
        return rough
    bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    try:
        cv2.grabCut(small, mask, None, bgd, fgd, 5, cv2.GC_INIT_WITH_MASK)
    except cv2.error:
        return rough
    m = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 1.0, 0.0).astype(np.float32)
    return np.clip(cv2.resize(m, (w, h), interpolation=cv2.INTER_LINEAR), 0, 1)


def refine_edges(rgb, alpha, detail=1.0):
    """Refina a máscara na faixa da borda com o filtro guiado (fios, pelos, transparências)."""
    h, w = alpha.shape
    r = max(2, int(round(max(h, w) / 260.0 * (0.6 + detail * 0.6))))
    band = (alpha > 0.02) & (alpha < 0.98)
    if cvx.HAVE_CV:
        cv2 = cvx.cv2
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
        band = cv2.dilate(band.astype(np.uint8), k) > 0
    gf = cvx.guided_filter(rgb, alpha, r, 1e-4 + (1 - detail) * 4e-3)
    gf = np.clip(gf, 0, 1)
    out = np.where(band, gf, (alpha > 0.5).astype(np.float32))
    # contraste suave na transição para não deixar a borda "lavada"
    return np.clip((out - 0.04) / 0.92, 0, 1).astype(np.float32)


def decontaminate(rgb, alpha, radius=None):
    """Estima a cor real do objeto nas bordas, tirando a influência do fundo."""
    h, w = alpha.shape
    radius = radius or max(3, int(max(h, w) / 120))
    bgw = (1 - alpha)[..., None]
    from ..imaging import gaussian
    num = gaussian(rgb * bgw, radius)
    den = gaussian(bgw, radius)
    B = num / np.maximum(den, 1e-4)
    a = alpha[..., None]
    F = (rgb - (1 - a) * B) / np.maximum(a, 0.05)
    edge = ((alpha > 0.03) & (alpha < 0.97))[..., None]
    out = np.where(edge, np.clip(F, 0, 1), rgb)
    return out.astype(np.float32)


def subject_mask(arr, quality="auto", detail=1.0, shift=0.0, feather=0.0):
    """Máscara (H×W, 0..1) do objeto principal.

    quality: auto | fast | max ; detail: 0..1 refinamento de borda;
    shift: −1..1 contrai/expande a borda ; feather: suavização extra (px).
    """
    rgb = np.clip(arr[..., :3], 0, 1).astype(np.float32)
    model = choose_model(quality)
    alpha = _predict(rgb, model) if model else _classic(rgb)
    if detail > 0:
        alpha = refine_edges(rgb, alpha, detail)
    if shift and cvx.HAVE_CV:
        cv2 = cvx.cv2
        r = max(1, int(abs(shift) * max(alpha.shape) / 200))
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
        alpha = (cv2.dilate if shift > 0 else cv2.erode)(alpha, k)
    if feather > 0:
        from ..imaging import gaussian_gray
        alpha = gaussian_gray(alpha, feather)
    if arr.shape[2] == 4 and arr[..., 3].min() < 0.99:
        alpha = alpha * arr[..., 3]
    return np.clip(alpha, 0, 1).astype(np.float32)


def remove_background(arr, quality="auto", detail=1.0, decon=True, shift=0.0, feather=0.0):
    """Recorta o objeto: retorna (imagem com cores descontaminadas, máscara)."""
    m = subject_mask(arr, quality, detail, shift, feather)
    out = arr.copy()
    if decon:
        out[..., :3] = decontaminate(np.clip(arr[..., :3], 0, 1), m)
    return out, m


def model_in_use(quality="auto"):
    m = choose_model(quality)
    if not m:
        return "análise de cor + GrabCut (sem modelo de IA instalado)"
    eng = "ONNX Runtime" if engine.have_ort() else "OpenCV"
    return "%s via %s" % (engine.MODELS[m]["name"], eng)
