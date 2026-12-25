"""Biblioteca de fotos: edições não destrutivas guardadas à parte e exportação em lote."""
import hashlib
import json
import os

from .adjustments import normalize, apply, is_default
from .imaging import load_image, pil_to_np, np_to_pil, save_image
from .paths import edits_dir

from .formats import RAW_EXT
IMAGE_EXT = (".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff", ".bmp", ".gif", ".heic", ".heif", ".avif",
             ".jp2", ".tga", ".psd", ".exr", ".hdr") + tuple("." + e for e in RAW_EXT)


def list_images(folder):
    try:
        names = sorted(os.listdir(folder), key=lambda s: s.lower())
    except OSError:
        return []
    return [os.path.join(folder, n) for n in names
            if n.lower().endswith(IMAGE_EXT) and not n.startswith(".")]


def _key(path):
    return hashlib.sha1(os.path.abspath(path).encode("utf-8")).hexdigest()


def load_edit(path):
    try:
        with open(os.path.join(edits_dir(), _key(path) + ".json"), "r", encoding="utf-8") as f:
            data = json.load(f)
        return normalize(data.get("params")), data.get("meta", {})
    except Exception:
        return normalize({}), {}


def save_edit(path, params, meta=None):
    fn = os.path.join(edits_dir(), _key(path) + ".json")
    if is_default(params) and not meta:
        try:
            os.remove(fn)
        except OSError:
            pass
        return
    with open(fn, "w", encoding="utf-8") as f:
        json.dump({"source": os.path.abspath(path), "params": normalize(params), "meta": meta or {}},
                  f, ensure_ascii=False)


def has_edit(path):
    return os.path.exists(os.path.join(edits_dir(), _key(path) + ".json"))


def export_one(src, dst_folder, params, fmt="jpg", quality=90, max_side=0, suffix=""):
    img = load_image(src)
    exif = img.info.get("exif")
    if max_side and max(img.size) > max_side:
        img.thumbnail((max_side, max_side))
    arr = apply(pil_to_np(img), params)
    base = os.path.splitext(os.path.basename(src))[0] + suffix
    out = os.path.join(dst_folder, base + "." + fmt)
    n = 1
    while os.path.exists(out):
        out = os.path.join(dst_folder, "%s-%d.%s" % (base, n, fmt))
        n += 1
    save_image(np_to_pil(arr), out, quality, exif=exif)
    return out


def export_batch(files, dst_folder, params_for, fmt="jpg", quality=90, max_side=0,
                 progress=None, cancelled=None):
    """params_for(path) -> params. progress(i, total, path). Retorna lista de saídas."""
    os.makedirs(dst_folder, exist_ok=True)
    outs = []
    for i, f in enumerate(files):
        if cancelled and cancelled():
            break
        if progress:
            progress(i, len(files), f)
        try:
            outs.append(export_one(f, dst_folder, params_for(f), fmt, quality, max_side))
        except Exception as e:  # segue com os próximos
            outs.append("ERRO: %s (%s)" % (f, e))
    if progress:
        progress(len(files), len(files), "")
    return outs
