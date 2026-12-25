"""Compatibilidade de arquivos: importação e exportação com cor correta.

Importa: PNG, JPEG, WebP, TIFF (inclusive 16 bits), BMP, GIF, ICO, TGA, PPM/PGM,
JPEG 2000, PSD (com camadas), OpenRaster .ora (com camadas), Krita .kra
(imagem combinada), HEIC/HEIF e AVIF (com pillow-heif / Pillow com AVIF, ou
heif-convert), RAW de câmera (rawpy, dcraw ou a prévia interna do RAW),
OpenEXR/HDR (tom ajustado), SVG (QtSvg ou rsvg-convert), PDF (pdftoppm).

Exporta: PNG (8/16 bits), JPEG (progressivo), WebP (com/sem perdas), TIFF
(LZW, 8/16 bits), BMP, GIF, ICO (vários tamanhos), TGA, PPM, JPEG 2000, AVIF/HEIF
(se disponível), PDF, SVG (vetorizado), PSD e OpenRaster (com camadas).

Cor: perfis ICC embutidos são convertidos para sRGB na abertura (LittleCMS) e o
sRGB é embutido nos arquivos exportados; EXIF é preservado quando existe.
"""
import io
import os
import shutil
import struct
import subprocess
import tempfile
import zipfile

import numpy as np
from PIL import Image, ImageOps

RAW_EXT = ("cr2", "cr3", "nef", "nrw", "arw", "srf", "sr2", "dng", "orf", "rw2", "raf", "pef", "srw", "x3f", "erf",
           "kdc", "mrw", "3fr", "iiq", "rwl")
LAYERED = ("psd", "ora", "kra")


def _have(mod):
    try:
        __import__(mod)
        return True
    except Exception:
        return False


def _pillow_feature(name):
    try:
        import warnings
        from PIL import features
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return bool(features.check(name))
    except Exception:
        return False


def heif_support():
    if _have("pillow_heif"):
        return "pillow-heif"
    if shutil.which("heif-convert") or shutil.which("heif-dec"):
        return "heif-convert"
    return None


def avif_support():
    if _pillow_feature("avif") or _have("pillow_avif") or _have("pillow_heif"):
        return True
    return bool(shutil.which("avifdec"))


def import_formats():
    """[(descrição, [extensões])] disponíveis neste computador."""
    f = [("Imagens comuns", ["png", "jpg", "jpeg", "jpe", "webp", "bmp", "gif", "tif", "tiff", "ico", "tga", "ppm", "pgm", "pbm", "pnm"]),
         ("Camadas (Photoshop, OpenRaster, Krita)", ["psd", "ora", "kra"]),
         ("RAW de câmera", list(RAW_EXT))]
    if _pillow_feature("jpg_2000"):
        f.append(("JPEG 2000", ["jp2", "j2k", "jpx"]))
    if heif_support():
        f.append(("HEIC / HEIF (iPhone)", ["heic", "heif"]))
    if avif_support():
        f.append(("AVIF", ["avif"]))
    f.append(("HDR / OpenEXR", ["hdr", "exr"]))
    if _have("PyQt5.QtSvg") or shutil.which("rsvg-convert"):
        f.append(("Vetor SVG", ["svg"]))
    if shutil.which("pdftocairo") or shutil.which("pdftoppm"):
        f.append(("PDF (1ª página)", ["pdf"]))
    return f


def open_filter(include_projects=True):
    allx = []
    parts = []
    for desc, exts in import_formats():
        allx += exts
        parts.append("%s (%s)" % (desc, " ".join("*." + e for e in exts)))
    if include_projects:
        allx = ["plab"] + allx
        parts.insert(0, "Projeto PixelLab (*.plab)")
    return "Todos os compatíveis (%s);;" % " ".join("*." + e for e in allx) + ";;".join(parts) + ";;Todos os arquivos (*)"


def export_formats():
    """[(id, descrição, extensão, suporta_16bits, suporta_alfa)]"""
    f = [("png", "PNG (sem perdas, transparência)", "png", True, True),
         ("jpg", "JPEG (fotos)", "jpg", False, False),
         ("webp", "WebP (web, com ou sem perdas)", "webp", False, True),
         ("tif", "TIFF (impressão, LZW)", "tif", True, True),
         ("psd", "Photoshop PSD (com camadas)", "psd", False, True),
         ("ora", "OpenRaster (camadas: GIMP, Krita, MyPaint)", "ora", False, True),
         ("pdf", "PDF", "pdf", False, False),
         ("svg", "SVG (vetorizado)", "svg", False, True),
         ("gif", "GIF", "gif", False, True),
         ("ico", "Ícone ICO (vários tamanhos)", "ico", False, True),
         ("bmp", "BMP", "bmp", False, False),
         ("tga", "TGA", "tga", False, True),
         ("ppm", "PPM", "ppm", False, False)]
    if _pillow_feature("jpg_2000"):
        f.append(("jp2", "JPEG 2000", "jp2", False, True))
    if _have("pillow_heif") or _pillow_feature("avif") or _have("pillow_avif"):
        f.append(("avif", "AVIF", "avif", False, True))
    if _have("pillow_heif"):
        f.append(("heic", "HEIC", "heic", False, True))
    return f


# ------------------------------------------------------------------ cor
def _to_srgb(img):
    """Converte o perfil ICC embutido para sRGB (cores corretas na tela e na edição)."""
    icc = img.info.get("icc_profile")
    if not icc:
        return img
    try:
        from PIL import ImageCms
        src = ImageCms.ImageCmsProfile(io.BytesIO(icc))
        desc = ImageCms.getProfileDescription(src) or ""
        if "srgb" in desc.lower().replace(" ", ""):
            return img
        dst = ImageCms.createProfile("sRGB")
        mode = "RGBA" if img.mode in ("RGBA", "LA", "PA") else "RGB"
        if img.mode not in ("RGB", "RGBA"):
            img = img.convert(mode)
        out = ImageCms.profileToProfile(img, src, dst, outputMode=mode)
        out.info = dict(img.info)
        out.info.pop("icc_profile", None)
        return out
    except Exception:
        return img


def srgb_bytes():
    try:
        from PIL import ImageCms
        p = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB"))
        return p.tobytes()
    except Exception:
        return None


def _exif_orientation(raw):
    """Lê a orientação do EXIF e devolve (orientação, EXIF com orientação = 1), sem depender da versão do Pillow."""
    try:
        off = 6 if raw[:6] == b"Exif\x00\x00" else 0
        t = raw[off:]
        e = "<" if t[:2] == b"II" else ">"
        ifd = struct.unpack(e + "I", t[4:8])[0]
        n = struct.unpack(e + "H", t[ifd:ifd + 2])[0]
        for i in range(n):
            p = ifd + 2 + 12 * i
            if struct.unpack(e + "H", t[p:p + 2])[0] == 0x0112:
                o = struct.unpack(e + "H", t[p + 8:p + 10])[0]
                b = bytearray(raw)
                b[off + p + 8:off + p + 10] = struct.pack(e + "H", 1)
                return o, bytes(b)
    except Exception:
        pass
    return 1, raw


def _apply_orientation(img, o):
    T = getattr(Image, "Transpose", Image)
    ops = {2: [T.FLIP_LEFT_RIGHT], 3: [T.ROTATE_180], 4: [T.FLIP_TOP_BOTTOM], 5: [T.TRANSPOSE],
           6: [T.ROTATE_270], 7: [T.TRANSVERSE], 8: [T.ROTATE_90]}.get(o, [])
    for op in ops:
        img = img.transpose(op)
    return img


def _oriented(img):
    """Gira a foto conforme o EXIF e devolve (imagem, EXIF corrigido)."""
    raw = img.info.get("exif")
    if not raw:
        return img, None
    o, fixed = _exif_orientation(raw)
    info = dict(img.info)
    if o != 1:
        img = _apply_orientation(img, o)
        img.info = info
    return img, fixed


# ------------------------------------------------------------------ leitura
def _hdr_to_ldr(f):
    """Tom ajustado (Reinhard) para imagens HDR/EXR."""
    f = np.maximum(f, 0)
    lum = 0.2126 * f[..., 0] + 0.7152 * f[..., 1] + 0.0722 * f[..., 2]
    key = np.exp(np.mean(np.log(lum + 1e-6)))
    scaled = f * (0.18 / max(key, 1e-6))
    out = scaled / (1 + scaled)
    return np.clip(out ** (1 / 2.2), 0, 1)


def _from_float(rgb, alpha=None):
    a = alpha if alpha is not None else np.ones(rgb.shape[:2], np.float32)
    arr = np.concatenate([np.clip(rgb, 0, 1), a[..., None]], 2)
    return Image.fromarray((arr * 255 + 0.5).astype(np.uint8), "RGBA")


def _read_cv(path):
    """16 bits, EXR e HDR via OpenCV (sem perder a faixa tonal)."""
    os.environ.setdefault("OPENCV_IO_ENABLE_OPENEXR", "1")
    import cv2
    im = cv2.imread(path, cv2.IMREAD_UNCHANGED | cv2.IMREAD_ANYDEPTH | cv2.IMREAD_ANYCOLOR)
    if im is None:
        return None
    if im.ndim == 2:
        im = np.repeat(im[..., None], 3, 2)
    alpha = None
    if im.shape[2] == 4:
        alpha = im[..., 3]
        im = im[..., :3]
    im = im[..., ::-1]
    if im.dtype == np.uint16:
        rgb = im.astype(np.float32) / 65535.0
        alpha = alpha.astype(np.float32) / 65535.0 if alpha is not None else None
    elif im.dtype in (np.float32, np.float64):
        rgb = _hdr_to_ldr(im.astype(np.float32))
        alpha = np.clip(alpha, 0, 1).astype(np.float32) if alpha is not None else None
    else:
        rgb = im.astype(np.float32) / 255.0
        alpha = alpha.astype(np.float32) / 255.0 if alpha is not None else None
    return _from_float(rgb, alpha)


def _read_raw(path):
    try:
        import rawpy
        with rawpy.imread(path) as raw:
            rgb = raw.postprocess(use_camera_wb=True, output_bps=8, no_auto_bright=False)
        return Image.fromarray(rgb, "RGB").convert("RGBA")
    except ImportError:
        pass
    for tool in ("dcraw_emu", "dcraw"):
        exe = shutil.which(tool)
        if exe:
            try:
                out = subprocess.run([exe, "-c", "-w", "-T", path] if tool == "dcraw" else [exe, "-w", "-T", "-Z", "-", path],
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120).stdout
                if out:
                    return Image.open(io.BytesIO(out)).convert("RGBA")
            except Exception:
                pass
    # sem decodificador RAW: usa a prévia JPEG em tamanho real que os RAWs trazem embutida
    with open(path, "rb") as f:
        data = f.read()
    best, pos = b"", 0
    while True:
        s = data.find(b"\xff\xd8\xff", pos)
        if s < 0:
            break
        e = data.find(b"\xff\xd9", s)
        while e >= 0:
            chunk = data[s:e + 2]
            try:
                Image.open(io.BytesIO(chunk)).verify()
                if len(chunk) > len(best):
                    best = chunk
                break
            except Exception:
                e = data.find(b"\xff\xd9", e + 2)
        pos = s + 3
    if not best:
        raise RuntimeError("Não foi possível ler este RAW (instale rawpy ou dcraw).")
    return _oriented(Image.open(io.BytesIO(best)))[0].convert("RGBA")


def _read_heif(path):
    if _have("pillow_heif"):
        import pillow_heif
        pillow_heif.register_heif_opener()
        try:
            pillow_heif.register_avif_opener()
        except Exception:
            pass
        return Image.open(path)
    tmpdir = tempfile.mkdtemp(prefix="pixellab-heif-")
    tmp = os.path.join(tmpdir, "saida.png")
    try:
        for tool in ("heif-convert", "heif-dec", "avifdec"):
            exe = shutil.which(tool)
            if exe:
                subprocess.run([exe, path, tmp], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
                if os.path.exists(tmp):
                    im = Image.open(tmp)
                    im.load()
                    return im
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
    raise RuntimeError("Para HEIC/AVIF instale pillow-heif ou libheif (heif-convert).")


def _read_svg(path, width=2048):
    try:
        from PyQt5.QtGui import QImage, QPainter, QGuiApplication
        from PyQt5.QtSvg import QSvgRenderer
        from PyQt5.QtCore import Qt, QRectF
        if QGuiApplication.instance() is None:
            os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
            _read_svg._app = QGuiApplication([])
        r = QSvgRenderer(path)
        if r.isValid():
            s = r.defaultSize()
            k = width / float(max(s.width(), s.height(), 1))
            img = QImage(max(1, int(s.width() * k)), max(1, int(s.height() * k)), QImage.Format_RGBA8888)
            img.fill(Qt.transparent)
            p = QPainter(img)
            r.render(p, QRectF(0, 0, img.width(), img.height()))
            p.end()
            ptr = img.constBits()
            ptr.setsize(img.byteCount())
            a = np.frombuffer(ptr, np.uint8).reshape(img.height(), img.bytesPerLine())[:, :img.width() * 4]
            return Image.fromarray(a.reshape(img.height(), img.width(), 4).copy(), "RGBA")
    except ImportError:
        pass
    exe = shutil.which("rsvg-convert")
    if exe:
        out = subprocess.run([exe, "-w", str(width), "-f", "png", path], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60).stdout
        return Image.open(io.BytesIO(out))
    raise RuntimeError("Para abrir SVG instale python3-pyqt5.qtsvg ou librsvg (rsvg-convert).")


def _read_pdf(path, dpi=300):
    """1ª página do PDF. pdftocairo é o mais fiel (sem suavizar imagens); pdftoppm como reserva."""
    tmp = tempfile.mkdtemp(prefix="pixellab-pdf-")
    try:
        for tool in ("pdftocairo", "pdftoppm"):
            exe = shutil.which(tool)
            if not exe:
                continue
            base = os.path.join(tmp, tool)
            subprocess.run([exe, "-png", "-r", str(dpi), "-f", "1", "-l", "1", "-singlefile", path, base],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=180)
            if os.path.exists(base + ".png"):
                im = Image.open(base + ".png")
                im.load()
                return im
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    raise RuntimeError("Para abrir PDF instale poppler-utils (pdftocairo/pdftoppm).")


def load(path):
    """Abre qualquer formato compatível como imagem PIL RGBA em sRGB (info preserva EXIF)."""
    ext = path.rsplit(".", 1)[-1].lower() if "." in path else ""
    if ext in RAW_EXT:
        return _read_raw(path)
    if ext in ("heic", "heif", "avif") and not (ext == "avif" and _pillow_feature("avif")):
        img = _read_heif(path)
    elif ext == "svg":
        img = _read_svg(path)
    elif ext == "pdf":
        img = _read_pdf(path)
    elif ext in ("exr", "hdr"):
        try:
            img = _read_cv(path)
        except ImportError:
            raise RuntimeError("Para abrir %s instale o OpenCV (python3-opencv)." % ext.upper())
        if img is None:
            raise RuntimeError("Este OpenCV não lê %s." % ext.upper())
    elif ext in ("ora", "kra"):
        with zipfile.ZipFile(path) as z:
            name = "mergedimage.png" if "mergedimage.png" in z.namelist() else "Thumbnails/thumbnail.png"
            img = Image.open(io.BytesIO(z.read(name)))
            img.load()
    else:
        img = Image.open(path)
        if img.mode in ("I;16", "I;16B", "I;16L", "I", "F") or (img.mode in ("RGB", "RGBA") and img.info.get("bits", 8) > 8):
            try:
                alt = _read_cv(path)
            except ImportError:                  # sem OpenCV: reduz para 8 bits pelo Pillow
                alt = None
                if img.mode in ("I;16", "I;16B", "I;16L", "I", "F"):
                    a = np.asarray(img).astype(np.float32)
                    a = a / (65535.0 if a.max() > 255 else 255.0)
                    img = Image.fromarray(np.clip(a * 255 + 0.5, 0, 255).astype(np.uint8), "L")
            if alt is not None:
                return alt
    if getattr(img, "is_animated", False):
        img.seek(0)
    img, exif = _oriented(img)
    img = _to_srgb(img)
    out = img.convert("RGBA")
    if exif:
        out.info["exif"] = exif
    return out


def load_layers(path):
    """Formatos com camadas → (largura, altura, [(nome, uint8 RGBA, visível, opacidade, modo[, máscara])])."""
    ext = path.rsplit(".", 1)[-1].lower()
    if ext == "ora":
        return _read_ora(path)
    if ext == "psd":
        return _read_psd(path)
    img = load(path)
    return img.width, img.height, [(os.path.basename(path), np.asarray(img, np.uint8).copy(), True, 1.0, "normal")]


def _read_ora(path):
    import xml.etree.ElementTree as ET
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("stack.xml"))
        W, H = int(root.get("w")), int(root.get("h"))
        layers = []
        for el in root.iter("layer"):
            src = el.get("src")
            im = Image.open(io.BytesIO(z.read(src))).convert("RGBA")
            canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            canvas.paste(im, (int(float(el.get("x", 0))), int(float(el.get("y", 0)))))
            blend = {"svg:multiply": "multiply", "svg:screen": "screen", "svg:overlay": "overlay", "svg:darken": "darken",
                     "svg:lighten": "lighten", "svg:difference": "difference", "svg:color-dodge": "color_dodge",
                     "svg:color-burn": "color_burn", "svg:soft-light": "soft_light"}.get(el.get("composite-op", ""), "normal")
            layers.append((el.get("name", "Camada"), np.asarray(canvas, np.uint8).copy(),
                           el.get("visibility", "visible") != "hidden", float(el.get("opacity", 1.0)), blend))
    return W, H, list(reversed(layers))          # ORA lista do topo para baixo


_PSD_BLEND = {b"norm": "normal", b"mul ": "multiply", b"scrn": "screen", b"over": "overlay", b"sLit": "soft_light",
              b"dark": "darken", b"lite": "lighten", b"diff": "difference", b"div ": "color_dodge", b"idiv": "color_burn"}


def _psd_channel(data, p, length, w, h, depth, L):
    """Decodifica um canal de camada (sem compressão, RLE/PackBits ou ZIP) → uint8 (h, w)."""
    import zlib
    if w <= 0 or h <= 0:
        return None
    comp = struct.unpack(">H", data[p:p + 2])[0]
    body = data[p + 2:p + length]
    bpp = depth // 8
    if comp == 0:
        raw = body[:w * h * bpp]
    elif comp == 1:
        cb = L // 2
        counts = np.frombuffer(body[:h * cb], ">u2" if cb == 2 else ">u4").astype(np.int64)
        stream = body[h * cb:h * cb + int(counts.sum())]
        raw = Image.frombytes("L", (w * bpp, h), stream, "packbits", "L").tobytes()
    else:
        raw = zlib.decompress(body)
        if comp == 3:                                        # ZIP com predição (delta por linha)
            if bpp == 1:
                raw = np.cumsum(np.frombuffer(raw, np.uint8).reshape(h, w), 1, dtype=np.uint8).tobytes()
            else:
                a = np.frombuffer(raw, ">u2").reshape(h, w).astype(np.uint16)
                raw = np.cumsum(a, 1, dtype=np.uint16).astype(">u2").tobytes()
    if bpp == 1:
        return np.frombuffer(raw, np.uint8, w * h).reshape(h, w)
    a = np.frombuffer(raw, ">u2", w * h).reshape(h, w)
    return (a.astype(np.float32) / 257.0 + 0.5).astype(np.uint8)


def _psd_parse(path):
    """Leitor próprio de camadas PSD/PSB (RGB 8/16 bits): pixels, nome Unicode, modo, opacidade,
    visibilidade e máscara de camada."""
    with open(path, "rb") as f:
        data = f.read()
    ver = struct.unpack(">H", data[4:6])[0]
    L = 8 if ver == 2 else 4
    nch_img, H, W, depth, cmode = struct.unpack(">HIIHH", data[12:26])
    if cmode != 3 or depth not in (8, 16):
        return W, H, []
    p = 26
    p += 4 + struct.unpack(">I", data[p:p + 4])[0]           # modo de cor
    p += 4 + struct.unpack(">I", data[p:p + 4])[0]           # recursos
    p += L                                                   # tamanho da seção de camadas
    if not struct.unpack(">Q" if L == 8 else ">I", data[p - L:p])[0]:
        return W, H, []
    p += L                                                   # tamanho das informações de camadas
    n = abs(struct.unpack(">h", data[p:p + 2])[0])
    p += 2
    recs = []
    for _ in range(n):
        t, l, b, r = struct.unpack(">iiii", data[p:p + 16])
        nch = struct.unpack(">H", data[p + 16:p + 18])[0]
        p += 18
        chans = []
        for _c in range(nch):
            cid = struct.unpack(">h", data[p:p + 2])[0]
            ln = struct.unpack(">Q" if L == 8 else ">I", data[p + 2:p + 2 + L])[0]
            chans.append((cid, ln))
            p += 2 + L
        key = data[p + 4:p + 8]
        op, flags = data[p + 8], data[p + 10]
        p += 12
        elen = struct.unpack(">I", data[p:p + 4])[0]
        p += 4
        ex, end = p, p + elen
        mlen = struct.unpack(">I", data[ex:ex + 4])[0]
        mask_rect = None
        if mlen >= 20:
            mt, ml, mb, mr = struct.unpack(">iiii", data[ex + 4:ex + 20])
            mask_rect = (mt, ml, mb, mr, data[ex + 20], data[ex + 21])
        ex += 4 + mlen
        ex += 4 + struct.unpack(">I", data[ex:ex + 4])[0]    # faixas de mesclagem
        nl = data[ex]
        name = data[ex + 1:ex + 1 + nl].decode("mac_roman", "replace")   # nome Pascal (MacRoman, como o Photoshop)
        ex += (1 + nl + 3) // 4 * 4
        section = 0
        while ex + 12 <= end:
            sig, k = data[ex:ex + 4], data[ex + 4:ex + 8]
            if sig not in (b"8BIM", b"8B64"):
                break
            ln = struct.unpack(">I", data[ex + 8:ex + 12])[0]
            body = data[ex + 12:ex + 12 + ln]
            if k == b"luni" and len(body) >= 4:                         # nome Unicode, quando existe
                c = struct.unpack(">I", body[:4])[0]
                name = body[4:4 + 2 * c].decode("utf-16-be", "replace").rstrip("\x00") or name
            elif k in (b"lsct", b"lsdk") and len(body) >= 4:
                section = struct.unpack(">I", body[:4])[0]
            ex += 12 + ln + (ln % 2 if sig == b"8B64" else 0)
        recs.append(dict(rect=(t, l, b, r), chans=chans, blend=_PSD_BLEND.get(key, "normal"), opacity=op / 255.0,
                         visible=not (flags & 2), name=name, section=section, mask_rect=mask_rect))
        p = end
    layers = []
    for rc in recs:                                          # os dados dos canais vêm logo depois dos registros
        t, l, b, r = rc["rect"]
        w, h = r - l, b - t
        planes = {}
        for cid, ln in rc["chans"]:
            if cid == -2 and rc["mask_rect"]:
                mt, ml, mb, mr = rc["mask_rect"][:4]
                planes[cid] = _psd_channel(data, p, ln, mr - ml, mb - mt, depth, L)
            elif cid >= -1:
                planes[cid] = _psd_channel(data, p, ln, w, h, depth, L)
            p += ln
        if rc["section"] or w <= 0 or h <= 0 or 0 not in planes:
            continue
        px = np.zeros((H, W, 4), np.uint8)
        y0, x0, y1, x1 = max(t, 0), max(l, 0), min(b, H), min(r, W)
        if y1 > y0 and x1 > x0:
            sl = (slice(y0 - t, y1 - t), slice(x0 - l, x1 - l))
            for i, cid in enumerate((0, 1, 2)):
                px[y0:y1, x0:x1, i] = planes.get(cid, planes[0])[sl]
            px[y0:y1, x0:x1, 3] = planes[-1][sl] if planes.get(-1) is not None else 255
        mask = None
        if planes.get(-2) is not None:
            mt, ml, mb, mr, default, mflags = rc["mask_rect"]
            mask = np.full((H, W), default, np.uint8)
            my0, mx0, my1, mx1 = max(mt, 0), max(ml, 0), min(mb, H), min(mr, W)
            if my1 > my0 and mx1 > mx0:
                mask[my0:my1, mx0:mx1] = planes[-2][my0 - mt:my1 - mt, mx0 - ml:mx1 - ml]
            if mflags & 2:                                   # máscara desativada
                mask = None
        layers.append((rc["name"] or "Camada", px, rc["visible"], rc["opacity"], rc["blend"], mask))
    return W, H, layers


def _read_psd(path):
    try:
        W, H, layers = _psd_parse(path)
    except Exception:
        layers = []
    if not layers:
        im = Image.open(path)
        W, H = im.size
        im.load()
        layers = [(os.path.basename(path), np.asarray(_to_srgb(im).convert("RGBA"), np.uint8).copy(), True, 1.0, "normal")]
    return W, H, layers


# ------------------------------------------------------------------ escrita
def save(img_or_arr, path, quality=92, bits=8, exif=None, layers=None, keep_alpha=True):
    """Salva no formato da extensão. 'layers' (lista do documento) é usado por PSD/ORA."""
    ext = path.rsplit(".", 1)[-1].lower()
    if ext in ("psd", "ora") and not layers:
        a = img_or_arr if isinstance(img_or_arr, np.ndarray) else np.asarray(img_or_arr.convert("RGBA"), np.float32) / 255.0
        if a.shape[2] == 3:
            a = np.concatenate([a, np.ones(a.shape[:2] + (1,), a.dtype)], 2)
        layers = [("Imagem", np.clip(a * 255 + 0.5, 0, 255).astype(np.uint8), True, 1.0, "normal")]
    if ext in ("psd", "ora"):
        return (write_psd if ext == "psd" else write_ora)(path, layers)
    if isinstance(img_or_arr, np.ndarray):
        arr = img_or_arr
        img = Image.fromarray(np.clip(arr * 255 + 0.5, 0, 255).astype(np.uint8), "RGBA" if arr.shape[2] == 4 else "RGB")
    else:
        img = img_or_arr
        arr = None
    if ext == "svg":
        from . import vectorize
        a = arr if arr is not None else np.asarray(img.convert("RGBA"), np.float32) / 255.0
        with open(path, "w", encoding="utf-8") as f:
            f.write(vectorize.svg_of(a, mode="color", colors=48, detail=80))
        return
    if bits == 16 and ext in ("png", "tif", "tiff") and not _have("cv2"):
        bits = 8                                 # 16 bits precisa do OpenCV; sem ele, salva em 8 bits
    if bits == 16 and ext in ("png", "tif", "tiff"):
        import cv2
        a = arr if arr is not None else np.asarray(img.convert("RGBA"), np.float32) / 255.0
        out = np.clip(a * 65535 + 0.5, 0, 65535).astype(np.uint16)
        out = out[..., [2, 1, 0, 3]] if out.shape[2] == 4 else out[..., ::-1]
        params = [cv2.IMWRITE_TIFF_COMPRESSION, 5] if ext.startswith("tif") else [cv2.IMWRITE_PNG_COMPRESSION, 6]
        cv2.imwrite(path, out, params)
        return
    icc = srgb_bytes()
    kw = {}
    if icc:
        kw["icc_profile"] = icc
    if exif and ext in ("jpg", "jpeg", "webp", "tif", "tiff", "png"):
        kw["exif"] = exif
    has_alpha = img.mode == "RGBA" and img.getextrema()[3][0] < 255

    def flat():
        if img.mode != "RGBA":
            return img.convert("RGB")
        bg = Image.new("RGB", img.size, (255, 255, 255))
        bg.paste(img, mask=img.split()[3])
        return bg

    if ext in ("jpg", "jpeg", "jpe"):
        flat().save(path, "JPEG", quality=int(quality), optimize=True, progressive=True, subsampling=0 if quality >= 90 else 2, **kw)
    elif ext == "webp":
        img.save(path, "WEBP", quality=int(quality), lossless=quality >= 100, method=6, **kw)
    elif ext in ("tif", "tiff"):
        (img if has_alpha and keep_alpha else img.convert("RGB")).save(path, "TIFF", compression="tiff_lzw", **kw)
    elif ext == "png":
        (img if keep_alpha else img.convert("RGB")).save(path, "PNG", optimize=True, **kw)
    elif ext == "bmp":
        flat().save(path, "BMP")
    elif ext == "gif":
        img.convert("RGBA").save(path, "GIF")
    elif ext == "ico":
        sizes = [s for s in (16, 24, 32, 48, 64, 128, 256) if s <= max(img.size)] or [16]
        side = max(img.size)                     # quadrado transparente (sem ImageOps.pad: Pillow antigo do Debian 10)
        sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        sq.paste(img.convert("RGBA"), ((side - img.width) // 2, (side - img.height) // 2))
        sq.save(path, "ICO", sizes=[(s, s) for s in sizes])
    elif ext == "tga":
        img.save(path, "TGA")
    elif ext in ("ppm", "pnm"):
        flat().save(path, "PPM")
    elif ext in ("jp2", "j2k"):
        img.save(path, "JPEG2000", quality_mode="rates", quality_layers=[max(1, int((100 - quality) / 2))])
    elif ext == "pdf":
        flat().save(path, "PDF", resolution=300.0, quality=95)
    elif ext in ("avif", "heic", "heif"):
        if _have("pillow_heif"):
            import pillow_heif
            pillow_heif.register_heif_opener()
            try:
                pillow_heif.register_avif_opener()
            except Exception:
                pass
        img.save(path, quality=int(quality))
    else:
        img.save(path)


def write_ora(path, layers):
    """OpenRaster: camadas em PNG + stack.xml (abre no GIMP, Krita e MyPaint)."""
    W, H = layers[0][1].shape[1], layers[0][1].shape[0]
    ops = {"multiply": "svg:multiply", "screen": "svg:screen", "overlay": "svg:overlay", "darken": "svg:darken",
           "lighten": "svg:lighten", "difference": "svg:difference", "color_dodge": "svg:color-dodge",
           "color_burn": "svg:color-burn", "soft_light": "svg:soft-light"}
    from xml.sax.saxutils import quoteattr
    items = []
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(zipfile.ZipInfo("mimetype"), "image/openraster")
        comp = np.zeros((H, W, 4), np.float32)
        from .imaging import composite_over
        for i, (name, px, vis, op, blend) in enumerate(layers):
            buf = io.BytesIO()
            Image.fromarray(px, "RGBA").save(buf, "PNG")
            z.writestr("data/layer%03d.png" % i, buf.getvalue(), zipfile.ZIP_DEFLATED)
            items.append('<layer name=%s src="data/layer%03d.png" x="0" y="0" opacity="%.3f" visibility="%s" composite-op="%s"/>'
                         % (quoteattr(name), i, op, "visible" if vis else "hidden", ops.get(blend, "svg:src-over")))
            if vis:
                comp = composite_over(px.astype(np.float32) / 255.0, comp, op, blend)
        xml = '<?xml version="1.0" encoding="UTF-8"?>\n<image version="0.0.3" w="%d" h="%d"><stack>%s</stack></image>' % (
            W, H, "".join(reversed(items)))
        z.writestr("stack.xml", xml, zipfile.ZIP_DEFLATED)
        merged = Image.fromarray(np.clip(comp * 255 + 0.5, 0, 255).astype(np.uint8), "RGBA")
        buf = io.BytesIO()
        merged.save(buf, "PNG")
        z.writestr("mergedimage.png", buf.getvalue(), zipfile.ZIP_DEFLATED)
        th = merged.copy()
        th.thumbnail((256, 256))
        buf = io.BytesIO()
        th.save(buf, "PNG")
        z.writestr("Thumbnails/thumbnail.png", buf.getvalue(), zipfile.ZIP_DEFLATED)


def write_psd(path, layers):
    """Photoshop PSD com camadas (RGBA 8 bits, sem compressão), compatível com
    Photoshop, GIMP, Krita, Affinity e Photopea."""
    W, H = layers[0][1].shape[1], layers[0][1].shape[0]
    keys = {"normal": b"norm", "multiply": b"mul ", "screen": b"scrn", "overlay": b"over", "soft_light": b"sLit",
            "darken": b"dark", "lighten": b"lite", "difference": b"diff", "color_dodge": b"div ", "color_burn": b"idiv"}
    from .imaging import composite_over
    recs = b""
    chans = b""
    comp = np.zeros((H, W, 4), np.float32)
    for name, px, vis, op, blend in layers:
        ys, xs = np.nonzero(px[..., 3] > 0)
        if len(ys):
            t, l, b, r = ys.min(), xs.min(), ys.max() + 1, xs.max() + 1
        else:
            t, l, b, r = 0, 0, 1, 1
        crop = px[t:b, l:r]
        data = [crop[..., 3], crop[..., 0], crop[..., 1], crop[..., 2]]
        ids = [-1, 0, 1, 2]
        rec = struct.pack(">iiii", t, l, b, r) + struct.pack(">H", 4)
        for cid, d in zip(ids, data):
            rec += struct.pack(">hI", cid, d.size + 2)
        nm = name.encode("mac_roman", "replace")[:255]
        pstr = bytes([len(nm)]) + nm
        pstr += b"\x00" * ((4 - len(pstr) % 4) % 4)
        uni = name.encode("utf-16-be")
        luni = b"8BIMluni" + struct.pack(">I", 4 + len(uni) + 2) + struct.pack(">I", len(name)) + uni + b"\x00\x00"
        if len(luni) % 2:
            luni += b"\x00"
        extra = struct.pack(">I", 0) + struct.pack(">I", 0) + pstr + luni
        flags = 0 if vis else 2
        rec += b"8BIM" + keys.get(blend, b"norm") + bytes([int(round(op * 255)), 0, flags, 0])
        rec += struct.pack(">I", len(extra)) + extra
        recs += rec
        for d in data:
            chans += struct.pack(">H", 0) + np.ascontiguousarray(d).tobytes()
        if vis:
            comp = composite_over(px.astype(np.float32) / 255.0, comp, op, blend)
    layer_info = struct.pack(">h", -len(layers)) + recs + chans
    if len(layer_info) % 2:
        layer_info += b"\x00"
    layer_info = struct.pack(">I", len(layer_info)) + layer_info
    lmi = layer_info + struct.pack(">I", 0)
    merged = np.clip(comp * 255 + 0.5, 0, 255).astype(np.uint8)
    with open(path, "wb") as f:
        f.write(b"8BPS" + struct.pack(">H", 1) + b"\x00" * 6 + struct.pack(">HIIHH", 4, H, W, 8, 3))
        f.write(struct.pack(">I", 0))                    # dados do modo de cor
        f.write(struct.pack(">I", 0))                    # recursos da imagem
        f.write(struct.pack(">I", len(lmi)) + lmi)
        f.write(struct.pack(">H", 0))                    # imagem combinada, sem compressão
        for c in (0, 1, 2, 3):
            f.write(np.ascontiguousarray(merged[..., c]).tobytes())
