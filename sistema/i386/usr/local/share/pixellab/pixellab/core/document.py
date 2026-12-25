"""Documento em camadas com histórico (desfazer/refazer) e formato de projeto .plab.

Cada camada guarda seus pixels em um array uint8 (H, W, 4) RGBA.
O histórico guarda apenas *referências* aos arrays: toda alteração cria uma
cópia nova da camada afetada, então as camadas que não mudaram são
compartilhadas entre os passos e o consumo de memória fica baixo.
"""
import io
import json
import zipfile

import numpy as np
from PIL import Image

from .imaging import composite_over


class Layer:
    _counter = 0

    def __init__(self, pixels, name=None, visible=True, opacity=1.0, blend="normal", locked=False, mask=None):
        Layer._counter += 1
        self.uid = Layer._counter
        self.pixels = np.ascontiguousarray(pixels, dtype=np.uint8)
        self.name = name or "Camada %d" % Layer._counter
        self.visible = visible
        self.opacity = float(opacity)
        self.blend = blend
        self.locked = locked
        self.mask = None if mask is None else np.ascontiguousarray(mask, dtype=np.uint8)  # 255 = visível

    @property
    def size(self):
        return self.pixels.shape[1], self.pixels.shape[0]

    def float(self):
        return self.pixels.astype(np.float32) / 255.0

    def set_float(self, arr):
        self.pixels = np.ascontiguousarray(np.clip(arr * 255 + 0.5, 0, 255).astype(np.uint8))

    def clone(self, name=None):
        return Layer(self.pixels.copy(), name or (self.name + " cópia"), self.visible,
                     self.opacity, self.blend, False, None if self.mask is None else self.mask.copy())

    def effective_u8(self):
        """Pixels com a máscara aplicada ao canal alfa (para exibir e compor)."""
        if self.mask is None:
            return self.pixels
        out = self.pixels.copy()
        out[..., 3] = (out[..., 3].astype(np.uint16) * self.mask // 255).astype(np.uint8)
        return out

    def effective_float(self):
        f = self.float()
        if self.mask is not None:
            f[..., 3] *= self.mask.astype(np.float32) / 255.0
        return f

    def snapshot(self):
        return (self.uid, self.pixels, self.name, self.visible, self.opacity, self.blend, self.locked, self.mask)

    @classmethod
    def from_snapshot(cls, s):
        L = cls.__new__(cls)
        if len(s) == 7:
            s = tuple(s) + (None,)
        (L.uid, L.pixels, L.name, L.visible, L.opacity, L.blend, L.locked, L.mask) = s
        return L


class Document:
    MAX_HISTORY = 40

    def __init__(self, width=1600, height=1000, background=(255, 255, 255, 255)):
        self.width = int(width)
        self.height = int(height)
        bg = np.zeros((self.height, self.width, 4), np.uint8)
        bg[...] = background
        self.layers = [Layer(bg, "Fundo")]
        self.active = 0
        self.path = None
        self.dirty = False
        self._undo = []
        self._redo = []
        self.listeners = []

    # ------------------------------------------------------------ fábrica
    @classmethod
    def from_image(cls, pil_img, name="Imagem"):
        img = pil_img.convert("RGBA")
        d = cls(img.width, img.height)
        d.layers = [Layer(np.asarray(img, np.uint8).copy(), name)]
        return d

    @classmethod
    def from_layers(cls, width, height, layers):
        """layers: [(nome, uint8 RGBA, visível, opacidade, modo[, máscara])] de baixo para cima."""
        d = cls(width, height)
        d.layers = [Layer(t[1], t[0], t[2], t[3], t[4], False, t[5] if len(t) > 5 else None) for t in layers] or d.layers
        d.active = len(d.layers) - 1
        return d

    def export_layers(self):
        """Camadas com a máscara aplicada, para PSD/ORA."""
        return [(l.name, l.effective_u8(), l.visible, l.opacity, l.blend) for l in self.layers]

    # ------------------------------------------------------------ histórico
    def _state(self):
        return ([l.snapshot() for l in self.layers], self.active, self.width, self.height)

    def _restore(self, st):
        snaps, self.active, self.width, self.height = st
        self.layers = [Layer.from_snapshot(s) for s in snaps]
        self.active = min(self.active, len(self.layers) - 1)

    def checkpoint(self, label=""):
        """Chamar ANTES de qualquer alteração."""
        self._undo.append((label, self._state()))
        if len(self._undo) > self.MAX_HISTORY:
            self._undo.pop(0)
        self._redo.clear()
        self.dirty = True

    def begin_pixel_edit(self, label="Pintura", index=None):
        """Registra o histórico e devolve a camada com pixels próprios (cópia)."""
        self.checkpoint(label)
        L = self.layers[self.active if index is None else index]
        L.pixels = L.pixels.copy()
        return L

    def begin_mask_edit(self, label="Editar máscara", index=None):
        self.checkpoint(label)
        L = self.layers[self.active if index is None else index]
        if L.mask is None:
            L.mask = np.full((self.height, self.width), 255, np.uint8)
        else:
            L.mask = L.mask.copy()
        return L

    # ------------------------------------------------------------ máscaras
    def _replace(self, idx, **kw):
        L = self.layers[idx]
        n = Layer.from_snapshot(L.snapshot())
        for k, v in kw.items():
            setattr(n, k, v)
        self.layers[idx] = n
        return n

    def add_mask(self, mask=None, idx=None, label="Adicionar máscara"):
        """mask: float 0..1 (H×W) ou None (máscara toda branca)."""
        idx = self.active if idx is None else idx
        self.checkpoint(label)
        m = np.full((self.height, self.width), 255, np.uint8) if mask is None else \
            np.clip(mask * 255 + 0.5, 0, 255).astype(np.uint8)
        self._replace(idx, mask=m)
        self.changed()

    def invert_mask(self, idx=None):
        idx = self.active if idx is None else idx
        if self.layers[idx].mask is None:
            return
        self.checkpoint("Inverter máscara")
        self._replace(idx, mask=255 - self.layers[idx].mask)
        self.changed()

    def delete_mask(self, idx=None):
        idx = self.active if idx is None else idx
        if self.layers[idx].mask is None:
            return
        self.checkpoint("Excluir máscara")
        self._replace(idx, mask=None)
        self.changed()

    def apply_mask(self, idx=None):
        """Incorpora a máscara aos pixels (torna o recorte definitivo)."""
        idx = self.active if idx is None else idx
        L = self.layers[idx]
        if L.mask is None:
            return
        self.checkpoint("Aplicar máscara")
        self._replace(idx, pixels=L.effective_u8().copy(), mask=None)
        self.changed()

    def can_undo(self):
        return bool(self._undo)

    def can_redo(self):
        return bool(self._redo)

    def undo(self):
        if not self._undo:
            return False
        label, st = self._undo.pop()
        self._redo.append((label, self._state()))
        self._restore(st)
        self.changed()
        return True

    def redo(self):
        if not self._redo:
            return False
        label, st = self._redo.pop()
        self._undo.append((label, self._state()))
        self._restore(st)
        self.changed()
        return True

    def history_labels(self):
        return [l for l, _ in self._undo]

    def changed(self):
        self.dirty = True
        for f in list(self.listeners):
            f()

    # ------------------------------------------------------------ camadas
    @property
    def current(self):
        return self.layers[self.active]

    def blank(self):
        return np.zeros((self.height, self.width, 4), np.uint8)

    def add_layer(self, pixels=None, name=None, index=None):
        self.checkpoint("Nova camada")
        if pixels is None:
            pixels = self.blank()
        else:
            pixels = self.fit_pixels(pixels)
        L = Layer(pixels, name)
        idx = self.active + 1 if index is None else index
        self.layers.insert(idx, L)
        self.active = idx
        self.changed()
        return L

    def fit_pixels(self, pixels, x=None, y=None):
        """Coloca uma imagem (qualquer tamanho) centralizada numa camada do documento."""
        h, w = pixels.shape[:2]
        if (w, h) == (self.width, self.height) and x is None:
            return pixels.copy()
        out = self.blank()
        x = (self.width - w) // 2 if x is None else int(x)
        y = (self.height - h) // 2 if y is None else int(y)
        sx0, sy0 = max(0, -x), max(0, -y)
        dx0, dy0 = max(0, x), max(0, y)
        cw = min(w - sx0, self.width - dx0)
        ch = min(h - sy0, self.height - dy0)
        if cw > 0 and ch > 0:
            out[dy0:dy0 + ch, dx0:dx0 + cw] = pixels[sy0:sy0 + ch, sx0:sx0 + cw]
        return out

    def delete_layer(self, idx=None):
        if len(self.layers) <= 1:
            return
        self.checkpoint("Excluir camada")
        idx = self.active if idx is None else idx
        self.layers.pop(idx)
        self.active = max(0, min(self.active, len(self.layers) - 1))
        self.changed()

    def duplicate_layer(self):
        self.checkpoint("Duplicar camada")
        L = self.current.clone()
        self.layers.insert(self.active + 1, L)
        self.active += 1
        self.changed()

    def move_layer(self, delta):
        i, j = self.active, self.active + delta
        if 0 <= j < len(self.layers):
            self.checkpoint("Mover camada")
            self.layers[i], self.layers[j] = self.layers[j], self.layers[i]
            self.active = j
            self.changed()

    def merge_down(self):
        i = self.active
        if i == 0:
            return
        self.checkpoint("Mesclar para baixo")
        top, bot = self.layers[i], self.layers[i - 1]
        res = composite_over(top.effective_float(), bot.effective_float(), top.opacity if top.visible else 0, top.blend)
        newbot = Layer(np.zeros((1, 1, 4), np.uint8), bot.name, bot.visible, bot.opacity, bot.blend)
        newbot.set_float(res)
        newbot.uid = bot.uid
        self.layers[i - 1] = newbot
        self.layers.pop(i)
        self.active = i - 1
        self.changed()

    def set_layer_prop(self, idx, **kw):
        self.checkpoint("Propriedades da camada")
        L = self.layers[idx]
        new = L.clone(L.name)
        new.pixels = L.pixels  # compartilha (não houve mudança de pixels)
        new.uid = L.uid
        for k, v in kw.items():
            setattr(new, k, v)
        self.layers[idx] = new
        self.changed()

    def flatten(self):
        """Imagem final (float RGBA) compondo todas as camadas visíveis."""
        out = np.zeros((self.height, self.width, 4), np.float32)
        for L in self.layers:
            if L.visible and L.opacity > 0:
                out = composite_over(L.effective_float(), out, L.opacity, L.blend)
        return out

    def flatten_pil(self):
        from .imaging import np_to_pil
        return np_to_pil(self.flatten())

    # ------------------------------------------------------------ imagem
    def _transform_all(self, fn, label):
        self.checkpoint(label)
        new = []
        for L in self.layers:
            n = Layer.from_snapshot(L.snapshot())
            n.pixels = np.ascontiguousarray(fn(L.pixels))
            if L.mask is not None:
                n.mask = np.ascontiguousarray(fn(L.mask[..., None].repeat(4, 2))[..., 0])
            new.append(n)
        self.layers = new
        self.height, self.width = self.layers[0].pixels.shape[:2]
        self.changed()

    def rotate90(self, clockwise=True):
        self._transform_all(lambda p: np.rot90(p, -1 if clockwise else 1), "Girar")

    def flip(self, horizontal=True):
        self._transform_all(lambda p: p[:, ::-1] if horizontal else p[::-1], "Espelhar")

    def crop(self, x0, y0, x1, y1):
        x0, x1 = sorted((int(max(0, x0)), int(min(self.width, x1))))
        y0, y1 = sorted((int(max(0, y0)), int(min(self.height, y1))))
        if x1 - x0 < 1 or y1 - y0 < 1:
            return
        self._transform_all(lambda p: p[y0:y1, x0:x1].copy(), "Recortar")

    def resize(self, w, h):
        def f(p):
            return np.asarray(Image.fromarray(p, "RGBA").resize((int(w), int(h)), Image.LANCZOS), np.uint8)
        self._transform_all(f, "Redimensionar imagem")

    def resize_canvas(self, w, h, anchor=(0.5, 0.5)):
        w, h = int(w), int(h)
        ox = int((w - self.width) * anchor[0])
        oy = int((h - self.height) * anchor[1])

        def f(p):
            out = np.zeros((h, w, 4), np.uint8)
            ph, pw = p.shape[:2]
            sx0, sy0 = max(0, -ox), max(0, -oy)
            dx0, dy0 = max(0, ox), max(0, oy)
            cw, ch = min(pw - sx0, w - dx0), min(ph - sy0, h - dy0)
            if cw > 0 and ch > 0:
                out[dy0:dy0 + ch, dx0:dx0 + cw] = p[sy0:sy0 + ch, sx0:sx0 + cw]
            return out
        self._transform_all(f, "Tamanho da tela")

    # ------------------------------------------------------------ arquivo
    def save_project(self, path):
        meta = {"format": "pixellab-project", "version": 1, "width": self.width,
                "height": self.height, "active": self.active, "layers": []}
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            for i, L in enumerate(self.layers):
                fn = "layers/%03d.png" % i
                buf = io.BytesIO()
                Image.fromarray(L.pixels, "RGBA").save(buf, "PNG")
                z.writestr(fn, buf.getvalue())
                entry = {"file": fn, "name": L.name, "visible": L.visible,
                         "opacity": L.opacity, "blend": L.blend, "locked": L.locked}
                if L.mask is not None:
                    mfn = "masks/%03d.png" % i
                    buf = io.BytesIO()
                    Image.fromarray(L.mask, "L").save(buf, "PNG")
                    z.writestr(mfn, buf.getvalue())
                    entry["mask"] = mfn
                meta["layers"].append(entry)
            prev = self.flatten_pil()
            prev.thumbnail((512, 512))
            buf = io.BytesIO()
            prev.save(buf, "PNG")
            z.writestr("preview.png", buf.getvalue())
            z.writestr("document.json", json.dumps(meta, ensure_ascii=False, indent=1))
        self.path = path
        self.dirty = False

    @classmethod
    def load_project(cls, path):
        with zipfile.ZipFile(path) as z:
            meta = json.loads(z.read("document.json").decode("utf-8"))
            d = cls(meta["width"], meta["height"])
            d.layers = []
            for lm in meta["layers"]:
                img = Image.open(io.BytesIO(z.read(lm["file"]))).convert("RGBA")
                mask = None
                if lm.get("mask"):
                    mask = np.asarray(Image.open(io.BytesIO(z.read(lm["mask"]))).convert("L"), np.uint8).copy()
                d.layers.append(Layer(np.asarray(img, np.uint8).copy(), lm.get("name"), lm.get("visible", True),
                                      lm.get("opacity", 1.0), lm.get("blend", "normal"), lm.get("locked", False), mask))
            d.active = min(meta.get("active", 0), len(d.layers) - 1)
        d.path = path
        d.dirty = False
        return d
