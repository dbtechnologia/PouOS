"""Testes de formatos de arquivo: ida e volta de todos os formatos, camadas, 16 bits, EXIF, importação."""
import sys, os, time, glob, subprocess, tempfile, shutil
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from PIL import Image
from pixellab.core import formats, imaging
from pixellab.core.document import Document
from pixellab.core import generate as G
D = tempfile.mkdtemp(prefix="pixellab-fmt-")
img = imaging.np_to_pil(G.generate_local("pôr do sol nas montanhas com floresta", "photo", (640, 427)))
a = np.asarray(img, np.float32) / 255.0
a[:60, :60, 3] = 0.0           # área transparente
ok = fail = 0
def report(name, good, extra=""):
    global ok, fail
    ok += good; fail += (not good)
    print(("OK  " if good else "FALHA ") + name, extra)
def diff(p, q):
    return float(np.abs(p[..., :3] * p[..., 3:4] - q[..., :3] * q[..., 3:4]).mean() * 255)
for fid, desc, ext, b16, alpha in formats.export_formats():
    p = os.path.join(D, "t." + ext)
    try:
        formats.save(a, p, quality=95)
        if ext == "svg":
            back = np.asarray(formats.load(p).resize(img.size), np.float32) / 255
        elif ext == "pdf":
            back = np.asarray(formats.load(p).convert("RGBA").resize(img.size), np.float32) / 255
        elif ext in ("psd", "ora"):
            back = np.asarray(formats.load(p), np.float32) / 255
        else:
            back = np.asarray(formats.load(p), np.float32) / 255
        ref = a.copy()
        if ext == "ico":
            from PIL import ImageOps
            sq = ImageOps.pad(Image.fromarray((a * 255 + .5).astype(np.uint8)), (max(img.size),) * 2, color=(0, 0, 0, 0))
            ref = np.asarray(sq.resize(back.shape[1::-1], Image.LANCZOS), np.float32) / 255
        if not alpha:
            ref = imaging.composite_over(a, np.ones_like(a))
        d = diff(ref, back)
        lim = {"jpg": 6, "webp": 6, "jp2": 8, "gif": 12, "svg": 25, "pdf": 8, "ico": 6}.get(ext, 1.0)
        report("%-5s %s" % (ext, desc), d <= lim, "erro médio %.2f/255  %d KB" % (d, os.path.getsize(p) // 1024))
    except Exception as e:
        report("%-5s %s" % (ext, desc), False, repr(e))
# 16 bits
grad = np.zeros((64, 1024, 4), np.float32); grad[..., :3] = np.linspace(0, 1, 1024)[None, :, None]; grad[..., 3] = 1
for ext in ("png", "tif"):
    p = os.path.join(D, "g16." + ext)
    formats.save(grad, p, bits=16)
    import cv2
    raw = cv2.imread(p, cv2.IMREAD_UNCHANGED)  # 16 bits exige OpenCV
    back = np.asarray(formats.load(p), np.float32) / 255
    report("16 bits %s" % ext, raw.dtype == np.uint16 and len(np.unique(raw[..., 0])) > 900 and diff(grad, back) < 0.6,
           "%s, %d níveis" % (raw.dtype, len(np.unique(raw[..., 0]))))
# camadas PSD/ORA
doc = Document.from_image(img, "Foto")
lay = np.zeros_like(doc.layers[0].pixels); lay[100:300, 150:400] = (255, 40, 40, 200)
doc.add_layer(lay, "Retângulo"); doc.layers[-1].blend = "multiply"; doc.layers[-1].opacity = 0.7
txt = np.zeros_like(lay); txt[350:420, 50:500] = (20, 60, 255, 255); doc.add_layer(txt, "Faixa azul"); doc.layers[-1].visible = False
L = doc.export_layers()
for ext in ("psd", "ora"):
    p = os.path.join(D, "camadas." + ext)
    formats.save(None, p, layers=L)
    W, H, back = formats.load_layers(p)
    names = [b[0] for b in back]
    same = all(np.abs(b[1].astype(int) - l[1].astype(int)).max() <= 1 for b, l in zip(back, L))
    meta = (ext == "psd") or ([b[2] for b in back] == [l[2] for l in L] and [b[4] for b in back] == [l[4] for l in L]
                              and all(abs(b[3] - l[3]) < 0.01 for b, l in zip(back, L)))
    report("camadas %s" % ext, (W, H) == doc.layers[0].size and names == [l[0] for l in L] and same and meta, str(names))
# PSD aberto por ferramenta independente (psd-tools se houver), GIMP?
try:
    from psd_tools import PSDImage
    psd = PSDImage.open(os.path.join(D, "camadas.psd"))  # leitor independente, se instalado
    report("PSD lido pelo psd-tools", [l.name for l in psd] == [l[0] for l in L], str([(l.name, l.blend_mode, l.opacity, l.visible) for l in psd]))
except ImportError:
    print("(psd-tools ausente)")
# ICC: arquivo Adobe RGB → sRGB
from PIL import ImageCms
try:
    prof = ImageCms.createProfile("LAB")
except Exception:
    prof = None
# metadados EXIF preservados no JPEG
ex = Image.Exif(); ex[0x010F] = "PixelLab Teste"; ex[0x0110] = "Modelo X"
Image.fromarray((a[..., :3] * 255).astype(np.uint8)).save(D + "/exif_in.jpg", exif=ex.tobytes())
im = formats.load(D + "/exif_in.jpg")
formats.save(np.asarray(im, np.float32) / 255, D + "/exif_out.jpg", exif=im.info.get("exif"))
e2 = Image.open(D + "/exif_out.jpg").getexif()
report("EXIF preservado", e2.get(0x010F) == "PixelLab Teste", str(dict(e2)))
report("perfil sRGB embutido", bool(Image.open(D + "/exif_out.jpg").info.get("icc_profile")))
# importação extra
subprocess.run(["rsvg-convert", "--version"], capture_output=True)
for ext, maker in (("svg", lambda p: open(p, "w").write('<svg xmlns="http://www.w3.org/2000/svg" width="200" height="100"><rect width="200" height="100" fill="#3080ff"/><circle cx="100" cy="50" r="40" fill="#fff"/></svg>')),):
    p = D + "/x." + ext; maker(p)
    im = formats.load(p)
    report("importar SVG", im.size[0] == 2048 and im.getpixel((1024, 512))[:3] == (255, 255, 255), str(im.size))
im = formats.load(D + "/t.pdf"); report("importar PDF", im.size[0] > 500, str(im.size))
# EXR / HDR
import cv2
hdr = (np.random.RandomState(1).rand(64, 64, 3) * 8).astype(np.float32)
cv2.imwrite(D + "/x.hdr", hdr)
try:
    im = formats.load(D + "/x.hdr"); report("importar HDR (Radiance)", im.size == (64, 64))
except Exception as e:
    report("importar HDR", False, repr(e))
os.environ["OPENCV_IO_ENABLE_OPENEXR"] = "1"
try:
    if cv2.imwrite(D + "/x.exr", hdr):
        im = formats.load(D + "/x.exr"); report("importar EXR", im.size == (64, 64))
    else:
        print("(OpenCV deste sistema sem escrita EXR)")
except Exception as e:
    print("(EXR indisponível neste OpenCV: %s)" % e)
# RAW: DNG com prévia JPEG embutida (simulado: TIFF+JPEG)
jpg = open(D + "/exif_out.jpg", "rb").read()
open(D + "/x.nef", "wb").write(b"II*\x00" + b"\x00" * 2000 + jpg + b"\x00" * 100)
im = formats.load(D + "/x.nef"); report("RAW (prévia embutida, sem dcraw)", im.size == img.size, str(im.size))
# GIF animado, TIFF multipágina, PNG paleta, PNG 16 bits cinza, BMP 1 bit
frames = [Image.new("RGB", (50, 50), c) for c in ("red", "green")]
frames[0].save(D + "/anim.gif", save_all=True, append_images=frames[1:])
report("GIF animado (1º quadro)", formats.load(D + "/anim.gif").getpixel((5, 5))[:3] == (255, 0, 0))
Image.fromarray((np.linspace(0, 65535, 256 * 64).reshape(64, 256)).astype(np.uint16)).save(D + "/g16gray.png")
im = formats.load(D + "/g16gray.png"); report("PNG 16 bits cinza", im.getpixel((255, 63))[0] >= 254 and im.mode == "RGBA")
Image.new("1", (40, 40), 1).save(D + "/b1.bmp"); report("BMP 1 bit", formats.load(D + "/b1.bmp").getpixel((0, 0)) == (255, 255, 255, 255))
Image.new("CMYK", (40, 40), (0, 255, 255, 0)).save(D + "/cmyk.jpg"); px = formats.load(D + "/cmyk.jpg").getpixel((5, 5))
report("JPEG CMYK", px[0] > 200 and px[1] < 60, str(px))
# KRA (zip com mergedimage.png)
import zipfile
with zipfile.ZipFile(D + "/x.kra", "w") as z:
    z.writestr("mimetype", "application/x-krita"); import io as _io; b = _io.BytesIO(); img.save(b, "PNG"); z.writestr("mergedimage.png", b.getvalue())
report("Krita .kra", formats.load(D + "/x.kra").size == img.size)
print("\n%d OK, %d falhas" % (ok, fail))
shutil.rmtree(D, ignore_errors=True)
sys.exit(1 if fail else 0)
