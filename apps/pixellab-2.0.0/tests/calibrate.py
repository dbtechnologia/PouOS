"""Calibração por dados do "Aprimorar automaticamente".

Método: fotos de licença livre (CC0/domínio público) são degradadas de propósito
(exposição, contraste, balanço de branco, saturação e desbotamento aleatórios,
com semente fixa). Os coeficientes do algoritmo são otimizados por busca
coordenada para que a foto aprimorada volte o mais perto possível do original
(distância média no espaço de cor CIELAB). Metade das fotos treina e a outra
metade valida (as de validação nunca são vistas na otimização).

    python3 tests/calibrate.py PASTA_DE_FOTOS [--salvar]
"""
import glob
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np

from pixellab.core import adjustments as A, smart, imaging, cvx  # noqa: E402

cv2 = cvx.cv2
KEYS = ["target", "ev_gain", "black_gain", "white_gain", "sh_gain", "hl_gain", "con_ref", "con_gain",
        "temp_gain", "tint_gain", "wb_p", "vib_ref", "vib_gain", "lv_gain", "sat_gain", "sat_ref"]


def lab(rgb):
    return cv2.cvtColor(np.clip(rgb, 0, 1).astype(np.float32), cv2.COLOR_RGB2LAB)


def delta_e(a, b):
    return float(np.sqrt(((lab(a) - lab(b)) ** 2).sum(-1)).mean())


def load_set(folder, side=256):
    files = sorted(glob.glob(os.path.join(folder, "**", "*.jpg"), recursive=True))
    out = []
    for f in files:
        try:
            a = imaging.pil_to_np(imaging.load_image(f))
        except Exception:
            continue
        h, w = a.shape[:2]
        k = side / float(max(h, w))
        out.append(imaging.resize(a, w * k, h * k, "lanczos"))
    return out


def degrade(img, rng):
    p = {"exposure": rng.uniform(-1.2, 1.0), "contrast": rng.uniform(-30, 20), "temperature": rng.uniform(-35, 35),
         "tint": rng.uniform(-20, 20), "saturation": rng.uniform(-35, 10), "fade": rng.uniform(0, 20)}
    return A.apply(img, p, with_geometry=False)


def make_pairs(imgs, per=3, seed=7):
    rng = np.random.RandomState(seed)
    return [(degrade(im, rng), im) for im in imgs for _ in range(per)]


def score(pairs, coef):
    c = dict(coef, clarity=0, sharpen=0)
    errs = [delta_e(A.apply(d, smart.auto_enhance(d, c), with_geometry=False)[..., :3], o[..., :3]) for d, o in pairs]
    return float(np.mean(errs))


def baselines(pairs):
    from PIL import ImageOps
    res = {"sem correção": np.mean([delta_e(d[..., :3], o[..., :3]) for d, o in pairs])}
    e = []
    for d, o in pairs:
        im = ImageOps.autocontrast(imaging.np_to_pil(d).convert("RGB"), cutoff=1)
        e.append(delta_e(imaging.pil_to_np(im)[..., :3], o[..., :3]))
    res["Pillow autocontraste"] = float(np.mean(e))
    e = []
    for d, o in pairs:
        L = cv2.cvtColor(cvx.u8(d[..., :3]), cv2.COLOR_RGB2LAB)
        L[..., 0] = cv2.createCLAHE(2.0, (8, 8)).apply(L[..., 0])
        e.append(delta_e(cvx.f32(cv2.cvtColor(L, cv2.COLOR_LAB2RGB)), o[..., :3]))
    res["OpenCV CLAHE"] = float(np.mean(e))
    e = []
    for d, o in pairs:   # mundo cinza + níveis automáticos (método clássico)
        x = d[..., :3] / np.maximum(d[..., :3].reshape(-1, 3).mean(0), 1e-3) * d[..., :3].mean()
        lo, hi = np.percentile(x, [1, 99])
        e.append(delta_e(np.clip((x - lo) / max(hi - lo, 1e-3), 0, 1), o[..., :3]))
    res["Mundo cinza + níveis"] = float(np.mean(e))
    return {k: round(float(v), 3) for k, v in res.items()}


def optimize(train, start, rounds=3):
    best = dict(start)
    for k, v in (("lv_gain", 0.6), ("sat_gain", 60.0)):   # ativa os novos componentes com valor inicial
        if not best.get(k):
            best[k] = v
    best_s = score(train, best)
    for r in range(rounds):
        step = [0.6, 0.75, 0.85, 0.9, 0.95][min(r, 4)]
        for k in KEYS:
            for f in (step, 1.0 / step):
                cand = dict(best)
                cand[k] = best[k] * f
                if k == "target":
                    cand[k] = float(np.clip(cand[k], 0.3, 0.6))
                if k == "wb_p":
                    cand[k] = float(np.clip(cand[k], 1.0, 8.0))
                if k == "lv_gain":
                    cand[k] = float(np.clip(cand[k], 0.0, 1.0))
                s = score(train, cand)
                if s < best_s - 1e-4:
                    best, best_s = cand, s
        print("  rodada %d: ΔE treino %.3f" % (r + 1, best_s), flush=True)
    return best, best_s


def main():
    folder = sys.argv[1] if len(sys.argv) > 1 else "dataset"
    t0 = time.time()
    imgs = load_set(folder)
    train_imgs, val_imgs = imgs[0::2], imgs[1::2]
    train, val = make_pairs(train_imgs), make_pairs(val_imgs, seed=11)
    print("fotos: %d (treino %d, validação %d) · pares degradados: %d/%d" % (len(imgs), len(train_imgs), len(val_imgs), len(train), len(val)))
    start = dict(smart.COEF)
    before = score(val, start)
    best, _ = optimize(train, start, rounds=5)
    after = score(val, best)
    base = baselines(val)
    report = {"auto_enhance": {k: round(float(best[k]), 4) for k in KEYS},
              "metrics": {"dataset": {"fotos": len(imgs), "pares_validacao": len(val)},
                          "deltaE_validacao": {"PixelLab (antes da calibração)": round(before, 3),
                                               "PixelLab (calibrado)": round(after, 3), **base}},
              "tempo_s": round(time.time() - t0, 1)}
    print(json.dumps(report["metrics"], ensure_ascii=False, indent=1))
    if "--salvar" in sys.argv:
        p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pixellab", "core", "calibration.json")
        old = {}
        if os.path.exists(p):
            with open(p, "r", encoding="utf-8") as f:
                old = json.load(f)
        old.update(report)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(old, f, ensure_ascii=False, indent=1)
        print("salvo em", p)


if __name__ == "__main__":
    main()
