"""Testes do núcleo (sem interface). Uso: python3 tests/test_core.py [--legacy-numpy]"""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
if "--legacy-numpy" in sys.argv:          # simula o numpy antigo do Debian 10 / Ubuntu 18.04
    del np.random.default_rng
from pixellab.core import adjustments as A, smart, effects, generate as G, presets, document, library, imaging

tmp = tempfile.mkdtemp()
img = G.generate_local("pôr do sol nas montanhas com floresta", "photo", (480, 320))
assert img.shape == (320, 480, 4) and np.isfinite(img).all()
for p in G.SUGGESTIONS:
    for s, _ in G.STYLES:
        x = G.generate_local(p, s, (160, 100)); assert x.shape == (100, 160, 4)
for name in presets.BUILTIN:
    assert np.isfinite(A.apply(img, presets.preset_params(name, .6))).all()
full = A.default_params()
for k, _, lo, hi, d, _s in A.SLIDERS:
    full[k] = hi if k != "levels_white" else 90
full.update(curve=[[0, .1], [.5, .6], [1, .9]], rotate=5, rot90=1, flip_h=True, crop=[.1, .1, .9, .9])
full["hsl"]["blue"] = [20, 30, -20]
out = A.apply(img, full); assert out.shape[2] == 4 and np.isfinite(out).all()
assert out.shape[0] > out.shape[1], "rot90 deveria inverter a orientação"
for e in effects.EFFECTS:
    assert e[3](img).shape == img.shape, e[0]
    r = effects.run(e[0], img, effects.defaults(e[0]))
    assert r.shape == img.shape and np.isfinite(r).all(), e[0]
sug = smart.auto_enhance(img); assert isinstance(sug, dict) and sug
h, w = 240, 320; yy, xx = np.mgrid[0:h, 0:w]
t = np.ones((h, w, 4), np.float32) * .7; t[..., 3] = 1
circ = (xx - 160) ** 2 + (yy - 120) ** 2 < 60 ** 2; t[circ, :3] = [.9, .1, .1]
m = smart.subject_mask(t); assert m[120, 160] > .9 and m[5, 5] < .1
assert abs(smart.magic_wand(t, 160, 120, .1).sum() / circ.sum() - 1) < .05
mask = np.zeros((h, w)); mask[110:130, 30:90] = 1
t2 = t.copy(); t2[110:130, 30:90, :3] = 0
assert np.abs(smart.repair(t2, mask)[120, 60, :3] - .7).max() < .12
assert smart.super_resolution(t, 2).shape == (480, 640, 4)
assert len(smart.palette(img, 4)) == 4
d = document.Document(100, 60); d.add_layer(); d.current.pixels[:] = [255, 0, 0, 128]
d.set_layer_prop(1, blend="multiply")
pth = os.path.join(tmp, "t.plab"); d.save_project(pth)
d2 = document.Document.load_project(pth); assert len(d2.layers) == 2 and d2.layers[1].blend == "multiply"
d2.rotate90(); assert (d2.width, d2.height) == (60, 100); d2.undo(); assert d2.width == 100
d2.crop(10, 10, 50, 40); assert (d2.width, d2.height) == (40, 30)
d2.undo(); d2.resize_canvas(200, 100); assert d2.width == 200
d2.merge_down(); assert len(d2.layers) == 1
os.environ["XDG_DATA_HOME"] = tmp
f = os.path.join(tmp, "a.jpg"); imaging.save_image(img, f)
library.save_edit(f, {"exposure": .5}); p, _ = library.load_edit(f); assert p["exposure"] == .5
outs = library.export_batch([f], os.path.join(tmp, "out"), lambda x: library.load_edit(x)[0], "png", 90, 200)
assert os.path.exists(outs[0])
# máscaras de camada
d3 = document.Document(80, 50); d3.add_layer(); d3.current.pixels[:] = [0, 0, 255, 255]
d3.add_mask(); assert d3.current.mask is not None and d3.current.mask.min() == 255
d3.current.mask[:, :40] = 0
assert d3.current.effective_u8()[10, 10, 3] == 0 and d3.current.effective_u8()[10, 60, 3] == 255
d3.save_project(os.path.join(tmp, "m.plab")); d4 = document.Document.load_project(os.path.join(tmp, "m.plab"))
assert d4.layers[1].mask is not None and d4.layers[1].mask[10, 10] == 0
# formatos: camadas PSD e ORA, 16 bits, EXIF, filtros
from pixellab.core import formats
for ext in ("psd", "ora"):
    pth = os.path.join(tmp, "c." + ext)
    imaging.save_image(None, pth, layers=d4.export_layers())
    W, H, L = formats.load_layers(pth)
    assert (W, H) == (80, 50) and len(L) == 2 and L[1][1][10, 10, 3] == 0 and L[1][1][10, 60, 2] == 255, ext
for ext in ("png", "jpg", "webp", "tif", "bmp", "gif", "ico", "tga", "pdf"):
    pth = os.path.join(tmp, "f." + ext); imaging.save_image(img, pth)
    assert imaging.load_image(pth).size[0] > 0, ext
imaging.save_image(img, os.path.join(tmp, "g.png"), bits=16) if __import__("pixellab.core.cvx", fromlist=["x"]).HAVE_CV else None
assert "*.psd" in formats.open_filter() and "*.plab" in formats.open_filter()
# vetorização: SVG válido, sem frestas grandes
from pixellab.core import vectorize
vr = vectorize.vectorize(img, colors=12, detail=60)
svg = vr.to_svg(); assert vr.shape_count > 5 and "<svg" in svg[:200] and svg.rstrip().endswith("</svg>")
if __import__("pixellab.core.cvx", fromlist=["x"]).HAVE_CV:
    ras = vr.rasterize(1.0); assert ras.shape[:2] == img.shape[:2]
    ras = ras.astype(np.float32) / 255.0 if ras.dtype == np.uint8 else ras
    assert np.abs(ras[..., :3] - img[..., :3]).mean() < 0.12
# assistente (regras offline)
from pixellab.core import assistant
acts, reply = assistant.parse_rules("aumente o contraste, remova o fundo e aplique vinheta")
names = [a.get("name") or a.get("id") or a.get("action") for a in acts]
assert names == ["adjust", "remove_bg", "vignette"], acts
# serviço para a IA do sistema: manifesto de ferramentas
from pixellab import service
man = service.manifest(); assert len(man["tools"]) >= 8 and all("name" in t["function"] for t in man["tools"])
print("núcleo OK", "(numpy antigo simulado)" if "--legacy-numpy" in sys.argv else "")
