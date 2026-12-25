"""Benchmark objetivo do PixelLab contra ferramentas de referência e métodos clássicos.

Usa fotos de licença livre (CC0 / domínio público) e gabaritos conhecidos:
* Recorte: objetos com transparência real (CC0) compostos sobre fundos reais →
  a máscara verdadeira é conhecida (método de "composição", padrão em matting).
* Super resolução: foto reduzida 4× e ampliada de volta, comparada ao original.
* Ruído: ruído gaussiano conhecido adicionado e removido.
* Textos/logomarcas: textos e símbolos sintéticos sobre fotos (máscara conhecida).
* Vetorização: fidelidade do SVG desenhado de volta × tamanho do arquivo.

    python3 tests/benchmark.py PASTA_DE_FOTOS PASTA_SINTETICA [saida.json]
"""
import glob
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np

from pixellab.core import imaging, smart, cvx, effects, vectorize  # noqa: E402
from pixellab.core.ai import segment, upscale, inpaint, textremove, engine  # noqa: E402

cv2 = cvx.cv2
R = {}


def psnr(a, b, mask=None):
    d = (np.clip(a, 0, 1) - np.clip(b, 0, 1)) ** 2
    m = d[mask].mean() if mask is not None else d.mean()
    return float(10 * np.log10(1.0 / max(m, 1e-10)))


def ssim(a, b):
    a = cv2.cvtColor(cvx.u8(a), cv2.COLOR_RGB2GRAY).astype(np.float64)
    b = cv2.cvtColor(cvx.u8(b), cv2.COLOR_RGB2GRAY).astype(np.float64)
    C1, C2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    mu1, mu2 = cv2.GaussianBlur(a, (11, 11), 1.5), cv2.GaussianBlur(b, (11, 11), 1.5)
    s1 = cv2.GaussianBlur(a * a, (11, 11), 1.5) - mu1 ** 2
    s2 = cv2.GaussianBlur(b * b, (11, 11), 1.5) - mu2 ** 2
    s12 = cv2.GaussianBlur(a * b, (11, 11), 1.5) - mu1 * mu2
    m = ((2 * mu1 * mu2 + C1) * (2 * s12 + C2)) / ((mu1 ** 2 + mu2 ** 2 + C1) * (s1 + s2 + C2))
    return float(m.mean())


def sharp(a):
    return float(cv2.Laplacian(cv2.cvtColor(cvx.u8(a), cv2.COLOR_RGB2GRAY), cv2.CV_64F).var())


def photos(folder, side=512, limit=40):
    fs = sorted(f for f in glob.glob(os.path.join(folder, "**", "*.jpg"), recursive=True))[:limit]
    out = []
    for f in fs:
        a = imaging.pil_to_np(imaging.load_image(f))
        h, w = a.shape[:2]
        k = side / float(max(h, w))
        out.append(imaging.resize(a, w * k, h * k, "lanczos") if k < 1 else a)
    return out


def table(name, rows, cols):
    R[name] = rows
    print("\n## " + name)
    print("| Método | " + " | ".join(cols) + " |")
    print("|---|" + "---|" * len(cols))
    for k, v in rows.items():
        print("| %s | %s |" % (k, " | ".join(("%.3f" % v[c]) if isinstance(v[c], float) else str(v[c]) for c in cols)))


# ------------------------------------------------------------------ recorte
def bench_matting(folder):
    cuts = sorted(glob.glob(os.path.join(folder, "recortes*", "*.png")))
    bgs = photos(os.path.join(folder, "ambientes"), 640, 20) or photos(folder, 640, 10)
    samples = []
    for i, f in enumerate(cuts):
        c = imaging.pil_to_np(imaging.load_image(f))
        if c[..., 3].min() > 0.9 or c[..., 3].mean() < 0.03:
            continue                         # sem transparência útil
        h, w = c.shape[:2]
        k = 560.0 / max(h, w)
        c = imaging.resize(c, w * k, h * k, "lanczos")
        bg = bgs[i % len(bgs)]
        H, W = max(bg.shape[0], c.shape[0] + 40), max(bg.shape[1], c.shape[1] + 40)
        bgr = imaging.resize(bg, W, H, "lanczos")
        y0, x0 = (H - c.shape[0]) // 2, (W - c.shape[1]) // 2
        gt = np.zeros((H, W), np.float32)
        gt[y0:y0 + c.shape[0], x0:x0 + c.shape[1]] = c[..., 3]
        fg = np.zeros((H, W, 3), np.float32)
        fg[y0:y0 + c.shape[0], x0:x0 + c.shape[1]] = c[..., :3]
        comp = fg * gt[..., None] + bgr[..., :3] * (1 - gt[..., None])
        samples.append((np.concatenate([comp, np.ones((H, W, 1), np.float32)], 2), gt))
    if not samples:
        print("\n(sem recortes com transparência para o benchmark de fundo)")
        return

    def metr(fn):
        iou, sad, t = [], [], 0
        for img, gt in samples:
            t0 = time.time()
            m = fn(img)
            t += time.time() - t0
            p, g = m > 0.5, gt > 0.5
            iou.append((p & g).sum() / max(1, (p | g).sum()))
            sad.append(np.abs(m - gt).mean())
        return {"IoU": float(np.mean(iou)), "erro médio do alfa": float(np.mean(sad)), "s/imagem": t / len(samples)}

    rows = {}
    if engine.available("isnet"):
        rows["PixelLab (IS-Net + refino de borda)"] = metr(lambda a: segment.subject_mask(a, "max", 1.0))
        rows["IS-Net sem refino (saída crua do modelo)"] = metr(lambda a: segment._predict(a[..., :3], "isnet"))
    if engine.available("u2netp"):
        rows["PixelLab rápido (U²-Net-p + refino)"] = metr(lambda a: segment.subject_mask(a, "fast", 1.0))
    rows["Clássico: GrabCut (sem IA)"] = metr(lambda a: segment._classic(np.clip(a[..., :3], 0, 1)))
    rembg = os.environ.get("REMBG_PY")
    if rembg and os.path.exists(rembg):
        masks, times = _rembg_batch(rembg, [img for img, _gt in samples])
        it = iter(zip(masks, times))
        res = metr(lambda a: next(it)[0])
        res["s/imagem"] = float(np.mean(times))      # só a inferência, com o modelo já carregado (comparação justa)
        rows["rembg (ferramenta pronta, modelo isnet-general-use)"] = res
    table("Remover fundo — %d composições com gabarito (objetos 3D CC0 com estruturas finas sobre fotos reais)" % len(samples),
          rows, ["IoU", "erro médio do alfa", "s/imagem"])


def _rembg_batch(py, imgs):
    """Roda o rembg num só processo: carrega o modelo uma vez e mede apenas cada recorte."""
    import tempfile
    d = tempfile.mkdtemp()
    for i, a in enumerate(imgs):
        imaging.save_image(a, os.path.join(d, "in%03d.png" % i))
    code = ("import sys, os, time, json; from rembg import remove, new_session; from PIL import Image; "
            "d=sys.argv[1]; n=int(sys.argv[2]); s=new_session('isnet-general-use'); ts=[]\n"
            "for i in range(n):\n"
            "    im=Image.open(os.path.join(d,'in%03d.png'%i)); im.load(); t=time.time()\n"
            "    out=remove(im, session=s); ts.append(time.time()-t); out.save(os.path.join(d,'out%03d.png'%i))\n"
            "json.dump(ts, open(os.path.join(d,'t.json'),'w'))")
    subprocess.run([py, "-c", code, d, str(len(imgs))], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                   env=dict(os.environ, U2NET_HOME=os.environ.get("PIXELLAB_MODELS", "")))
    masks = [imaging.pil_to_np(imaging.load_image(os.path.join(d, "out%03d.png" % i)))[..., 3] for i in range(len(imgs))]
    with open(os.path.join(d, "t.json")) as f:
        return masks, json.load(f)


# ------------------------------------------------------------------ super resolução
def bench_sr(folder):
    imgs = [im[:256, :256] for im in photos(folder, 512, 16) if im.shape[0] >= 256 and im.shape[1] >= 256]
    rows = {}

    def run(name, fn):
        P, S, SH, t = [], [], [], 0
        for im in imgs:
            lo = imaging.resize(im, 64, 64, "lanczos")
            t0 = time.time()
            up = fn(lo)[..., :3]
            t += time.time() - t0
            P.append(psnr(up, im[..., :3]))
            S.append(ssim(up, im[..., :3]))
            SH.append(sharp(up) / max(sharp(im[..., :3]), 1e-6))
        rows[name] = {"PSNR dB": float(np.mean(P)), "SSIM": float(np.mean(S)), "nitidez vs original": float(np.mean(SH)),
                      "s/imagem": t / len(imgs)}
    run("Bicúbica (referência)", lambda a: cv2.resize(a, (256, 256), interpolation=cv2.INTER_CUBIC))
    run("Lanczos", lambda a: cv2.resize(a, (256, 256), interpolation=cv2.INTER_LANCZOS4))
    run("PixelLab clássico (sem modelo)", lambda a: upscale._classic(a, 4))
    if engine.available("realesrgan"):
        run("PixelLab Real-ESRGAN (IA)", lambda a: upscale.upscale(a, 4))
    table("Super resolução 4× — %d recortes de 256 px" % len(imgs), rows, ["PSNR dB", "SSIM", "nitidez vs original", "s/imagem"])


# ------------------------------------------------------------------ ruído
def bench_denoise(folder):
    imgs = photos(folder, 384, 16)
    rng = np.random.RandomState(3)
    noisy = [(np.clip(im[..., :3] + rng.normal(0, 20 / 255.0, im[..., :3].shape), 0, 1).astype(np.float32), im[..., :3]) for im in imgs]
    rows = {}

    def run(name, fn):
        P, S, t = [], [], 0
        for n, o in noisy:
            t0 = time.time()
            r = fn(n)
            t += time.time() - t0
            P.append(psnr(r, o))
            S.append(ssim(r, o))
        rows[name] = {"PSNR dB": float(np.mean(P)), "SSIM": float(np.mean(S)), "s/imagem": t / len(noisy)}
    run("Sem tratamento", lambda n: n)
    run("Desfoque gaussiano", lambda n: cv2.GaussianBlur(n, (0, 0), 1.0))
    run("Mediana 3×3", lambda n: cvx.f32(cv2.medianBlur(cvx.u8(n), 3)))
    run("Bilateral", lambda n: cv2.bilateralFilter(n, 7, 0.1, 5))
    run("PixelLab (adaptativo: estima o ruído + médias não locais + filtro guiado)",
        lambda n: smart.denoise(np.concatenate([n, np.ones(n.shape[:2] + (1,), np.float32)], 2), 50)[..., :3])
    table("Redução de ruído — %d fotos, ruído σ=20" % len(noisy), rows, ["PSNR dB", "SSIM", "s/imagem"])
    rows = {}
    for sig in (10, 35):
        rng = np.random.RandomState(5)
        nz = [(np.clip(im[..., :3] + rng.normal(0, sig / 255.0, im[..., :3].shape), 0, 1).astype(np.float32), im[..., :3]) for im in imgs]
        for name, fn in (("Desfoque gaussiano", lambda n: cv2.GaussianBlur(n, (0, 0), 1.0)),
                         ("PixelLab adaptativo", lambda n: cvx.denoise_nlm(n, 50))):
            rows["%s — σ=%d" % (name, sig)] = {"PSNR dB": float(np.mean([psnr(fn(n), o) for n, o in nz])),
                                              "SSIM": float(np.mean([ssim(fn(n), o) for n, o in nz]))}
    table("Redução de ruído — outros níveis", rows, ["PSNR dB", "SSIM"])


# ------------------------------------------------------------------ textos
def bench_text(synth):
    files = sorted(f for f in glob.glob(os.path.join(synth, "*.png")) if "_" not in os.path.basename(f))
    if not files:
        return
    data = []
    for f in files:
        a = imaging.pil_to_np(imaging.load_image(f))
        gt = imaging.pil_to_np(imaging.load_image(f.replace(".png", "_mask.png")))[..., 0] > 0.5
        o = imaging.pil_to_np(imaging.load_image(f.replace(".png", "_orig.png")))
        if gt.sum() > 50:
            data.append((a, gt, o))
    rows = {}

    def det(name, fn):
        rec, fp, t = [], [], 0
        for a, gt, o in data:
            t0 = time.time()
            p = fn(a) > 0.5
            t += time.time() - t0
            rec.append((p & gt).sum() / max(1, gt.sum()))
            far = ~(cv2.dilate(gt.astype(np.uint8), np.ones((15, 15), np.uint8)) > 0)
            fp.append((p & far).sum() / float(p.size))
        rows[name] = {"cobertura": float(np.mean(rec)), "falso positivo": float(np.mean(fp)), "s/imagem": t / len(data)}
    if textremove.available():
        det("PixelLab (PP-OCRv3 + máscara de letras + logos)", lambda a: textremove.detect(a)[0])
    det("Clássico: OpenCV MSER (sem IA)", _mser)
    table("Detecção de textos/logomarcas — %d imagens" % len(data), rows, ["cobertura", "falso positivo", "s/imagem"])

    rows = {}
    for name, how in (("PixelLab IA (LaMa)", "max"), ("Preenchimento por conteúdo (shift-map)", "shift"),
                      ("OpenCV Telea (clássico)", "telea"), ("Difusão com textura", "diffusion")):
        if how == "max" and inpaint.method("max") != "lama":
            continue
        P, S, t = [], [], 0
        for a, gt, o in data[:20]:
            t0 = time.time()
            m = cv2.dilate(gt.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(np.float32)
            r = inpaint.inpaint(a, m, how)
            t += time.time() - t0
            P.append(psnr(r[..., :3], o[..., :3], m > 0))
            S.append(ssim(r[..., :3], o[..., :3]))
        rows[name] = {"PSNR na área dB": float(np.mean(P)), "SSIM": float(np.mean(S)), "s/imagem": t / min(20, len(data))}
    table("Preenchimento da área removida — %d imagens (máscara verdadeira)" % min(20, len(data)), rows,
          ["PSNR na área dB", "SSIM", "s/imagem"])


def _mser(a):
    g = cv2.cvtColor(cvx.u8(a[..., :3]), cv2.COLOR_RGB2GRAY)
    mser = cv2.MSER_create()
    regions, _ = mser.detectRegions(g)
    m = np.zeros(g.shape, np.uint8)
    for r in regions:
        x, y, w, h = cv2.boundingRect(r)
        if 0.1 < w / float(h + 1e-6) < 10 and 6 < h < g.shape[0] / 6:
            m[r[:, 1], r[:, 0]] = 255
    return cv2.dilate(m, np.ones((5, 5), np.uint8)).astype(np.float32) / 255.0


# ------------------------------------------------------------------ vetorização
def bench_vector(folder):
    imgs = photos(folder, 512, 10)
    rows = {}
    for mode, n in (("color", 24), ("color", 48), ("poster", 8)):
        P, S, KB, t = [], [], [], 0
        for im in imgs:
            t0 = time.time()
            r = vectorize.vectorize(im, mode, n, 70)
            svg = r.to_svg()
            t += time.time() - t0
            ras = r.rasterize(1.0).astype(np.float32) / 255.0
            P.append(psnr(ras[..., :3], im[..., :3]))
            S.append(ssim(ras[..., :3], im[..., :3]))
            KB.append(len(svg) / 1024.0)
        rows["PixelLab %s, %d cores" % (mode, n)] = {"PSNR dB": float(np.mean(P)), "SSIM": float(np.mean(S)),
                                                     "SVG KB": float(np.mean(KB)), "s/imagem": t / len(imgs)}
    P, S = [], []
    for im in imgs:      # referência: só reduzir cores, sem vetorizar (limite superior da quantização)
        q = imaging.pil_to_np(imaging.np_to_pil(im).convert("RGB").quantize(24).convert("RGB"))
        P.append(psnr(q[..., :3], im[..., :3]))
        S.append(ssim(q[..., :3], im[..., :3]))
    rows["Referência: imagem com 24 cores (pixels, sem vetor)"] = {"PSNR dB": float(np.mean(P)), "SSIM": float(np.mean(S)),
                                                                    "SVG KB": "—", "s/imagem": "—"}
    table("Vetorização — %d fotos" % len(imgs), rows, ["PSNR dB", "SSIM", "SVG KB", "s/imagem"])


# ------------------------------------------------------------------ aprimoramento automático (calibração)
def bench_enhance():
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pixellab", "core", "calibration.json")
    try:
        with open(path, encoding="utf-8") as f:
            m = json.load(f)["metrics"]
    except Exception:
        return
    rows = {k: {"ΔE médio (menor é melhor)": float(v)} for k, v in sorted(m["deltaE_validacao"].items(), key=lambda kv: kv[1])}
    table("Aprimorar automático — %d fotos, %d pares de validação degradados (ΔE CIELAB até o original)"
          % (m["dataset"]["fotos"], m["dataset"]["pares_validacao"]), rows, ["ΔE médio (menor é melhor)"])


# ------------------------------------------------------------------ formatos de arquivo
def bench_formats(folder):
    import tempfile
    from pixellab.core import formats
    img = photos(os.path.join(folder, "bichos"), 1024, 1) or photos(folder, 1024, 1)
    if not img:
        return
    a = img[0].copy()
    a[:80, :80, 3] = 0.0
    tmp = tempfile.mkdtemp()
    rows = {}
    for fid, desc, ext, b16, alpha in formats.export_formats():
        p = os.path.join(tmp, "t." + ext)
        t0 = time.time()
        formats.save(a, p, quality=92)
        t1 = time.time()
        back = imaging.pil_to_np(formats.load(p))
        t2 = time.time()
        ref = a if alpha else imaging.composite_over(a, np.ones_like(a))
        if ext == "ico":                     # ícone: quadrado de até 256 px
            from PIL import ImageOps
            sq = ImageOps.pad(imaging.np_to_pil(ref), (max(a.shape[:2]),) * 2, color=(0, 0, 0, 0))
            ref = imaging.pil_to_np(sq.resize(back.shape[1::-1], 1))
        elif back.shape != a.shape:
            back = imaging.resize(back, a.shape[1], a.shape[0])
        err = float(np.abs(ref[..., :3] * ref[..., 3:4] - back[..., :3] * back[..., 3:4]).mean() * 255)
        rows[desc] = {"erro médio /255": err, "KB": "%d" % (os.path.getsize(p) // 1024),
                      "salvar s": t1 - t0, "abrir s": t2 - t1, "transparência": "sim" if alpha else "não"}
    table("Formatos — ida e volta de uma foto de %dx%d (salvar e abrir de novo; SVG é vetorizado e ICO reduzido a 256 px por natureza)"
          % (a.shape[1], a.shape[0]), rows,
          ["erro médio /255", "KB", "salvar s", "abrir s", "transparência"])


def main():
    folder = sys.argv[1] if len(sys.argv) > 1 else "dataset"
    synth = sys.argv[2] if len(sys.argv) > 2 else "synth"
    out = sys.argv[3] if len(sys.argv) > 3 else None
    t0 = time.time()
    from pixellab.core import hw
    print("# Benchmark do PixelLab\n")
    for k, v in hw.profile().summary():
        print("- %s: %s" % (k, v))
    bench_matting(folder)
    bench_sr(folder)
    bench_denoise(folder)
    bench_text(synth)
    bench_vector(folder)
    bench_enhance()
    bench_formats(folder)
    print("\nTempo total: %.0f s" % (time.time() - t0))
    if out:
        with open(out, "w", encoding="utf-8") as f:
            json.dump(R, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
