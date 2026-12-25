"""Tela de desenho do Editor: exibe as camadas e trata as ferramentas."""
import math

import numpy as np
from PyQt5.QtCore import Qt, QPointF, QRectF, pyqtSignal, QRect
from PyQt5.QtGui import (QPainter, QImage, QColor, QPen, QPainterPath, QBrush, QFont,
                         QLinearGradient, QPolygonF, QCursor, QTransform)
from PyQt5.QtWidgets import QWidget, QApplication

from ..core import smart
from ..core.imaging import qimage_to_np, composite_over
from . import theme, accel
from .common import checker_brush

COMP = {
    "normal": QPainter.CompositionMode_SourceOver, "multiply": QPainter.CompositionMode_Multiply,
    "screen": QPainter.CompositionMode_Screen, "overlay": QPainter.CompositionMode_Overlay,
    "soft_light": QPainter.CompositionMode_SoftLight, "darken": QPainter.CompositionMode_Darken,
    "lighten": QPainter.CompositionMode_Lighten, "difference": QPainter.CompositionMode_Difference,
    "color_dodge": QPainter.CompositionMode_ColorDodge, "color_burn": QPainter.CompositionMode_ColorBurn,
}


def np_qimage(pixels):
    h, w = pixels.shape[:2]
    buf = np.ascontiguousarray(pixels)
    return QImage(buf.data, w, h, 4 * w, QImage.Format_RGBA8888).copy()


def new_buffer(w, h):
    img = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    return img


def buffer_to_np(img):
    return qimage_to_np(img)  # float RGBA não pré-multiplicado


def stamp(layer_pixels, buf_float, opacity=1.0, mode="paint", mask=None, blend="normal"):
    """Aplica um buffer (float RGBA) sobre os pixels uint8 de uma camada, só na área usada."""
    a = buf_float[..., 3]
    ys, xs = np.nonzero(a > 0.001)
    if len(ys) == 0:
        return layer_pixels
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    region = layer_pixels[y0:y1, x0:x1].astype(np.float32) / 255.0
    b = buf_float[y0:y1, x0:x1].copy()
    if mask is not None:
        b[..., 3] *= mask[y0:y1, x0:x1]
    if mode == "erase":
        region[..., 3] *= (1 - b[..., 3] * opacity)
        out = region
    else:
        out = composite_over(b, region, opacity, blend)
    layer_pixels[y0:y1, x0:x1] = np.clip(out * 255 + 0.5, 0, 255).astype(np.uint8)
    return layer_pixels


class Canvas(accel.surface_base()):
    colorPicked = pyqtSignal(QColor)
    status = pyqtSignal(str)
    selectionChanged = pyqtSignal()
    cropPending = pyqtSignal(bool)
    requestText = pyqtSignal(float, float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumSize(300, 200)
        self.doc = None
        self.zoom = 1.0
        self.offset = QPointF(0, 0)
        self.fitted = True
        self.tool = "brush"
        self.fg = QColor("#7c5cff")
        self.bg = QColor("#ffffff")
        self.opts = {"size": 24, "opacity": 100, "hardness": 80, "tolerance": 20, "shape": "rect",
                     "shape_fill": True, "shape_stroke": 0, "gradient": "linear", "contiguous": True}
        self.selection = None      # máscara float H×W
        self._sel_edge = None      # QImage com o contorno
        self._cache = {}
        self._buffer = None
        self._buffer_mode = None
        self._last = None
        self._press = None
        self._drag_rect = None
        self._lasso = None
        self._move_delta = None
        self._pan = None
        self._space = False
        self.preview = None        # (índice da camada, pixels uint8) para pré-visualização de ajustes
        self.crop_rect = None
        self.cursor_pos = None
        self.edit_mask = False     # pincel/borracha atuam na máscara da camada
        self._comp = {}            # cache das composições abaixo/acima da camada ativa
        self._mask_overlay = None

    # ------------------------------------------------------------ documento
    def set_doc(self, doc, view=None):
        self.doc = doc
        self._cache.clear()
        self.selection = None
        self._sel_edge = None
        self.crop_rect = None
        self.preview = None
        if view:
            self.zoom, self.offset, self.fitted = view
        else:
            self.fitted = True
        self.update()

    def view_state(self):
        return (self.zoom, QPointF(self.offset), self.fitted)

    def refresh(self):
        self._cache.clear()
        self._comp.clear()
        self._mask_overlay = None
        if self.doc is not None and self.selection is not None and self.selection.shape != (self.doc.height, self.doc.width):
            self.set_selection(None)
        self.update()

    def layer_image(self, L):
        c = self._cache.get(L.uid)
        if c is not None and c[0] is L.pixels and c[1] is L.mask:
            return c[2]
        img = np_qimage(L.effective_u8())
        self._cache[L.uid] = (L.pixels, L.mask, img)
        return img

    def _group_key(self, idxs):
        return tuple((L.uid, id(L.pixels), id(L.mask), L.visible, L.opacity, L.blend)
                     for L in (self.doc.layers[i] for i in idxs))

    def _group_image(self, idxs, name):
        """Composição em cache de um grupo de camadas (evita redesenhar tudo a cada traço)."""
        key = self._group_key(idxs)
        c = self._comp.get(name)
        if c is not None and c[0] == key:
            return c[1]
        img = QImage(self.doc.width, self.doc.height, QImage.Format_ARGB32_Premultiplied)
        img.fill(Qt.transparent)
        p = QPainter(img)
        for i in idxs:
            L = self.doc.layers[i]
            if not L.visible:
                continue
            p.setOpacity(L.opacity)
            p.setCompositionMode(COMP.get(L.blend, QPainter.CompositionMode_SourceOver))
            p.drawImage(0, 0, self.layer_image(L))
        p.end()
        self._comp[name] = (key, img)
        return img

    def _mask_image(self, L):
        c = self._mask_overlay
        if c is not None and c[0] is L.mask:
            return c[1]
        ov = np.zeros(L.mask.shape + (4,), np.uint8)
        ov[..., 0] = 255
        ov[..., 1] = 40
        ov[..., 2] = 80
        ov[..., 3] = ((255 - L.mask.astype(np.uint16)) * 120 // 255).astype(np.uint8)
        img = np_qimage(ov)
        self._mask_overlay = (L.mask, img)
        return img

    # ------------------------------------------------------------ geometria
    def _fit_zoom(self):
        if not self.doc:
            return 1
        return max(0.02, min((self.width() - 40) / self.doc.width, (self.height() - 40) / self.doc.height, 1.0))

    def scale(self):
        if self.fitted:
            self.zoom = self._fit_zoom()
        return self.zoom

    def origin(self):
        s = self.scale()
        return QPointF((self.width() - self.doc.width * s) / 2 + self.offset.x(),
                       (self.height() - self.doc.height * s) / 2 + self.offset.y())

    def to_img(self, pos):
        o = self.origin()
        s = self.scale()
        return QPointF((pos.x() - o.x()) / s, (pos.y() - o.y()) / s)

    def zoom_by(self, f, anchor=None):
        if not self.doc:
            return
        old = self.scale()
        anchor = anchor or QPointF(self.width() / 2, self.height() / 2)
        ip = self.to_img(anchor)
        self.fitted = False
        self.zoom = max(0.02, min(32.0, old * f))
        o = self.origin()
        self.offset += anchor - QPointF(o.x() + ip.x() * self.zoom, o.y() + ip.y() * self.zoom)
        self.update()
        self.status.emit("Zoom %d%%" % round(self.zoom * 100))

    def fit(self):
        self.fitted = True
        self.offset = QPointF(0, 0)
        self.update()

    def actual(self):
        self.fitted = False
        self.zoom = 1.0
        self.offset = QPointF(0, 0)
        self.update()

    # ------------------------------------------------------------ seleção
    def set_selection(self, mask):
        self.selection = mask
        if mask is None:
            self._sel_edge = None
        else:
            m = mask > 0.5
            edge = m ^ (np.roll(m, 1, 0) & np.roll(m, -1, 0) & np.roll(m, 1, 1) & np.roll(m, -1, 1))
            edge &= m
            img = np.zeros(m.shape + (4,), np.uint8)
            yy, xx = np.nonzero(edge)
            alt = ((yy + xx) // 4) % 2 == 0
            img[yy, xx] = np.where(alt[:, None], [255, 255, 255, 255], [20, 20, 30, 255])
            self._sel_edge = np_qimage(img)
        self.selectionChanged.emit()
        self.update()

    def selection_bbox(self):
        if self.selection is None:
            return None
        ys, xs = np.nonzero(self.selection > 0.5)
        if not len(ys):
            return None
        return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1

    def _path_mask(self, path):
        img = QImage(self.doc.width, self.doc.height, QImage.Format_Grayscale8)
        img.fill(0)
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillPath(path, QColor(255, 255, 255))
        p.end()
        ptr = img.constBits()
        ptr.setsize(img.byteCount())
        a = np.frombuffer(ptr, np.uint8).reshape(img.height(), img.bytesPerLine())[:, :img.width()]
        return a.astype(np.float32) / 255.0

    def combine_selection(self, mask, mods):
        if self.selection is not None and mods & Qt.ShiftModifier:
            mask = np.maximum(self.selection, mask)
        elif self.selection is not None and mods & Qt.AltModifier:
            mask = self.selection * (1 - mask)
        if mask.max() < 0.5:
            mask = None
        self.set_selection(mask)

    # ------------------------------------------------------------ desenho
    def render(self):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(theme.colors()["canvas"]))
        if not self.doc:
            p.setPen(QColor(theme.colors()["muted"]))
            p.drawText(self.rect(), Qt.AlignCenter, "Crie um novo documento ou abra uma imagem\n(Arquivo ▸ Novo / Abrir)")
            return
        s = self.scale()
        o = self.origin()
        r = QRectF(o.x(), o.y(), self.doc.width * s, self.doc.height * s)
        # sombra
        p.fillRect(r.translated(0, 4), QColor(0, 0, 0, 60))
        p.fillRect(r, checker_brush(8))
        p.save()
        p.translate(o)
        p.scale(s, s)
        p.setRenderHint(QPainter.SmoothPixmapTransform, s < 1.5)
        p.setClipRect(QRectF(0, 0, self.doc.width, self.doc.height))
        act = self.doc.active
        n = len(self.doc.layers)
        below = list(range(0, act))
        above = list(range(act + 1, n))
        if below:
            p.drawImage(0, 0, self._group_image(below, "below"))
        for i in [act]:
            L = self.doc.layers[i]
            if not L.visible:
                continue
            if self.preview is not None and self.preview[0] == i:
                pv = self.preview[1]
                if L.mask is not None and pv.shape[:2] == L.mask.shape:
                    pv = pv.copy()
                    pv[..., 3] = (pv[..., 3].astype(np.uint16) * L.mask // 255).astype(np.uint8)
                img = np_qimage(pv)
            else:
                img = self.layer_image(L)
            p.setOpacity(L.opacity)
            p.setCompositionMode(COMP.get(L.blend, QPainter.CompositionMode_SourceOver))
            dx = dy = 0
            if self._move_delta is not None:
                dx, dy = self._move_delta
            if self._buffer is not None and self._buffer_mode == "erase":
                tmp = img.convertToFormat(QImage.Format_ARGB32_Premultiplied)
                tp = QPainter(tmp)
                tp.setOpacity(self.opts["opacity"] / 100.0)
                tp.setCompositionMode(QPainter.CompositionMode_DestinationOut)
                tp.drawImage(0, 0, self._buffer)
                tp.end()
                img = tmp
            p.drawImage(QPointF(dx, dy), img)
            if self._buffer is not None and self._buffer_mode in ("paint", "heal", "mask"):
                p.setOpacity(L.opacity * (self.opts["opacity"] / 100.0 if self._buffer_mode == "paint" else 0.55))
                p.setCompositionMode(QPainter.CompositionMode_SourceOver)
                p.drawImage(0, 0, self._buffer)
        if above:
            p.setOpacity(1)
            if all(self.doc.layers[i].blend == "normal" for i in above):
                p.setCompositionMode(QPainter.CompositionMode_SourceOver)
                p.drawImage(0, 0, self._group_image(above, "above"))
            else:
                for i in above:
                    L = self.doc.layers[i]
                    if not L.visible:
                        continue
                    p.setOpacity(L.opacity)
                    p.setCompositionMode(COMP.get(L.blend, QPainter.CompositionMode_SourceOver))
                    p.drawImage(0, 0, self.layer_image(L))
        if self.edit_mask and self.doc.current.mask is not None:
            p.setOpacity(1)
            p.setCompositionMode(QPainter.CompositionMode_SourceOver)
            p.drawImage(0, 0, self._mask_image(self.doc.current))
        p.setOpacity(1)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        if self._buffer is not None and self._buffer_mode == "overlay":
            p.drawImage(0, 0, self._buffer)
        if self._sel_edge is not None:
            p.drawImage(0, 0, self._sel_edge)
        p.restore()

        # sobreposições em coordenadas da tela
        pen = QPen(QColor("white"), 1, Qt.DashLine)
        if self._drag_rect is not None and self.tool in ("rect_sel", "ellipse_sel", "crop", "shape", "gradient"):
            a, b = self._drag_rect
            sa = QPointF(o.x() + a.x() * s, o.y() + a.y() * s)
            sb = QPointF(o.x() + b.x() * s, o.y() + b.y() * s)
            p.setPen(pen)
            if self.tool == "gradient":
                p.setPen(QPen(QColor("white"), 2))
                p.drawLine(sa, sb)
                p.drawEllipse(sa, 4, 4)
                p.drawEllipse(sb, 4, 4)
            elif self.tool == "ellipse_sel":
                p.drawEllipse(QRectF(sa, sb).normalized())
            elif self.tool != "shape":
                p.drawRect(QRectF(sa, sb).normalized())
        if self._lasso:
            p.setPen(pen)
            poly = QPolygonF([QPointF(o.x() + q.x() * s, o.y() + q.y() * s) for q in self._lasso])
            p.drawPolyline(poly)
        if self.crop_rect is not None:
            x0, y0, x1, y1 = self.crop_rect
            cr = QRectF(o.x() + x0 * s, o.y() + y0 * s, (x1 - x0) * s, (y1 - y0) * s)
            path = QPainterPath()
            path.addRect(r)
            path.addRect(cr)
            p.fillPath(path, QColor(0, 0, 0, 140))
            p.setPen(QPen(QColor("white"), 1.5))
            p.drawRect(cr)
            p.setPen(QPen(QColor(255, 255, 255, 100), 1))
            for k in (1, 2):
                p.drawLine(QPointF(cr.left() + cr.width() * k / 3, cr.top()), QPointF(cr.left() + cr.width() * k / 3, cr.bottom()))
                p.drawLine(QPointF(cr.left(), cr.top() + cr.height() * k / 3), QPointF(cr.right(), cr.top() + cr.height() * k / 3))
        # contorno do pincel
        if self.cursor_pos is not None and self.tool in ("brush", "eraser", "heal"):
            rad = self.opts["size"] * s / 2
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(QPen(QColor(0, 0, 0, 160), 1))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(self.cursor_pos, rad + 1, rad + 1)
            p.setPen(QPen(QColor(255, 255, 255, 220), 1))
            p.drawEllipse(self.cursor_pos, rad, rad)

    # ------------------------------------------------------------ eventos
    def wheelEvent(self, e):
        self.zoom_by(1.15 if e.angleDelta().y() > 0 else 1 / 1.15, QPointF(e.pos()))

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Space and not e.isAutoRepeat():
            self._space = True
            self.setCursor(Qt.OpenHandCursor)
        elif e.key() in (Qt.Key_Return, Qt.Key_Enter) and self.crop_rect is not None:
            self.apply_crop()
        elif e.key() == Qt.Key_Escape:
            self.crop_rect = None
            self.cropPending.emit(False)
            self.update()
        elif e.key() == Qt.Key_BracketLeft:
            self.opts["size"] = max(1, int(self.opts["size"] / 1.2))
            self.update()
        elif e.key() == Qt.Key_BracketRight:
            self.opts["size"] = min(1000, int(self.opts["size"] * 1.2) + 1)
            self.update()
        else:
            super().keyPressEvent(e)

    def keyReleaseEvent(self, e):
        if e.key() == Qt.Key_Space and not e.isAutoRepeat():
            self._space = False
            self.update_cursor()
        super().keyReleaseEvent(e)

    def update_cursor(self):
        cur = {"hand": Qt.OpenHandCursor, "move": Qt.SizeAllCursor, "text": Qt.IBeamCursor,
               "picker": Qt.CrossCursor, "brush": Qt.BlankCursor, "eraser": Qt.BlankCursor,
               "heal": Qt.BlankCursor}.get(self.tool, Qt.CrossCursor)
        self.setCursor(cur)

    def set_tool(self, t):
        if self.crop_rect is not None and t != "crop":
            self.crop_rect = None
            self.cropPending.emit(False)
        self.tool = t
        self.update_cursor()
        self.update()

    def mousePressEvent(self, e):
        if not self.doc:
            return
        self.setFocus()
        ip = self.to_img(e.pos())
        if e.button() == Qt.MiddleButton or self._space or self.tool == "hand":
            self._pan = (QPointF(e.pos()), QPointF(self.offset))
            if self.fitted:
                self.zoom = self.scale()
                self.fitted = False
            self.setCursor(Qt.ClosedHandCursor)
            return
        if e.button() != Qt.LeftButton:
            return
        L = self.doc.current
        t = self.tool
        self._press = ip
        if t in ("brush", "eraser", "heal"):
            if L.locked and t != "heal":
                self.status.emit("A camada está bloqueada")
                return
            self._buffer = new_buffer(self.doc.width, self.doc.height)
            self._buffer_mode = {"brush": "paint", "eraser": "erase", "heal": "heal"}[t]
            if self.edit_mask and t in ("brush", "eraser"):
                self._buffer_mode = "mask"
                self._mask_reveal = (t == "eraser")
            self._last = ip
            self._dab(ip, ip)
        elif t == "move":
            self._move_delta = (0, 0)
        elif t in ("rect_sel", "ellipse_sel", "crop", "shape", "gradient"):
            if t == "crop" and self.crop_rect is not None:
                self._crop_drag = self._crop_hit(ip)
                if self._crop_drag:
                    self._crop_start = (ip, list(self.crop_rect))
                    return
            self._drag_rect = (ip, ip)
        elif t == "lasso":
            self._lasso = [ip]
        elif t == "wand":
            if 0 <= ip.x() < self.doc.width and 0 <= ip.y() < self.doc.height:
                QApplication.setOverrideCursor(Qt.WaitCursor)
                try:
                    m = smart.magic_wand(L.float(), ip.x(), ip.y(), self.opts["tolerance"] / 100.0,
                                         self.opts["contiguous"])
                finally:
                    QApplication.restoreOverrideCursor()
                self.combine_selection(m, e.modifiers())
        elif t == "fill":
            self.flood_fill(ip)
        elif t == "picker":
            self.pick(ip)
        elif t == "text":
            self.requestText.emit(ip.x(), ip.y())

    def _crop_hit(self, ip):
        x0, y0, x1, y1 = self.crop_rect
        tol = 12 / self.scale()
        h = ""
        if abs(ip.y() - y0) < tol:
            h += "t"
        elif abs(ip.y() - y1) < tol:
            h += "b"
        if abs(ip.x() - x0) < tol:
            h += "l"
        elif abs(ip.x() - x1) < tol:
            h += "r"
        if not h and x0 < ip.x() < x1 and y0 < ip.y() < y1:
            h = "move"
        return h or None

    def mouseMoveEvent(self, e):
        self.cursor_pos = QPointF(e.pos())
        if not self.doc:
            return
        ip = self.to_img(e.pos())
        if 0 <= ip.x() < self.doc.width and 0 <= ip.y() < self.doc.height:
            self.status.emit("x: %d  y: %d   |   %d × %d px   |   zoom %d%%" % (ip.x(), ip.y(), self.doc.width, self.doc.height, round(self.scale() * 100)))
        if self._pan:
            self.offset = self._pan[1] + (QPointF(e.pos()) - self._pan[0])
            self.update()
            return
        if not (e.buttons() & Qt.LeftButton):
            if self.tool in ("brush", "eraser", "heal"):
                self.update()
            return
        t = self.tool
        if self._buffer is not None and t in ("brush", "eraser", "heal"):
            self._dab(self._last, ip)
            self._last = ip
        elif t == "move" and self._move_delta is not None:
            self._move_delta = (int(ip.x() - self._press.x()), int(ip.y() - self._press.y()))
        elif t == "crop" and getattr(self, "_crop_drag", None):
            h = self._crop_drag
            p0, c0 = self._crop_start
            dx, dy = ip.x() - p0.x(), ip.y() - p0.y()
            x0, y0, x1, y1 = c0
            if h == "move":
                w, hh = x1 - x0, y1 - y0
                x0 = min(max(0, x0 + dx), self.doc.width - w)
                y0 = min(max(0, y0 + dy), self.doc.height - hh)
                x1, y1 = x0 + w, y0 + hh
            else:
                if "l" in h:
                    x0 = min(x0 + dx, x1 - 4)
                if "r" in h:
                    x1 = max(x1 + dx, x0 + 4)
                if "t" in h:
                    y0 = min(y0 + dy, y1 - 4)
                if "b" in h:
                    y1 = max(y1 + dy, y0 + 4)
            self.crop_rect = [max(0, x0), max(0, y0), min(self.doc.width, x1), min(self.doc.height, y1)]
        elif self._drag_rect is not None:
            a = self._drag_rect[0]
            if e.modifiers() & Qt.ShiftModifier and t != "gradient":
                d = max(abs(ip.x() - a.x()), abs(ip.y() - a.y()))
                ip = QPointF(a.x() + math.copysign(d, ip.x() - a.x()), a.y() + math.copysign(d, ip.y() - a.y()))
            self._drag_rect = (a, ip)
            if t == "shape":
                self._shape_preview()
        elif self._lasso is not None:
            self._lasso.append(ip)
        self.update()

    def mouseReleaseEvent(self, e):
        if self._pan:
            self._pan = None
            self.update_cursor()
            return
        if not self.doc or e.button() != Qt.LeftButton:
            return
        t = self.tool
        if self._buffer is not None and t in ("brush", "eraser", "heal"):
            self._commit_stroke()
        elif t == "move" and self._move_delta is not None:
            dx, dy = self._move_delta
            self._move_delta = None
            if dx or dy:
                self.move_layer(dx, dy)
        elif t == "crop" and getattr(self, "_crop_drag", None):
            self._crop_drag = None
        elif self._drag_rect is not None:
            a, b = self._drag_rect
            self._drag_rect = None
            rect = QRectF(a, b).normalized()
            if t in ("rect_sel", "ellipse_sel"):
                if rect.width() < 2 or rect.height() < 2:
                    if not (e.modifiers() & (Qt.ShiftModifier | Qt.AltModifier)):
                        self.set_selection(None)
                else:
                    path = QPainterPath()
                    (path.addRect if t == "rect_sel" else path.addEllipse)(rect)
                    self.combine_selection(self._path_mask(path), e.modifiers())
            elif t == "crop":
                if rect.width() > 4 and rect.height() > 4:
                    self.crop_rect = [max(0, rect.left()), max(0, rect.top()),
                                      min(self.doc.width, rect.right()), min(self.doc.height, rect.bottom())]
                    self.cropPending.emit(True)
            elif t == "shape":
                if rect.width() > 2 or rect.height() > 2:
                    self._commit_shape(a, b)
                self._buffer = None
            elif t == "gradient":
                if (b - a).manhattanLength() > 3:
                    self.gradient(a, b)
        elif self._lasso is not None:
            pts = self._lasso
            self._lasso = None
            if len(pts) > 3:
                path = QPainterPath()
                path.addPolygon(QPolygonF(pts))
                path.closeSubpath()
                self.combine_selection(self._path_mask(path), e.modifiers())
        self.update()

    def leaveEvent(self, e):
        self.cursor_pos = None
        self.update()

    # ------------------------------------------------------------ pincel
    def _dab(self, a, b):
        p = QPainter(self._buffer)
        p.setRenderHint(QPainter.Antialiasing)
        size = max(1, self.opts["size"])
        col = QColor(self.fg) if self._buffer_mode == "paint" else (
            QColor(60, 200, 120) if self._buffer_mode == "mask" and getattr(self, "_mask_reveal", False) else QColor(255, 60, 90))
        col.setAlpha(255)
        hard = self.opts["hardness"] / 100.0
        if hard >= 0.95 or size < 4:
            p.setPen(QPen(col, size, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawLine(a, b)
        else:
            # pincel macio: carimbos com gradiente radial ao longo do traço
            from PyQt5.QtGui import QRadialGradient
            dist = math.hypot(b.x() - a.x(), b.y() - a.y())
            step = max(1.0, size * 0.15)
            n = max(1, int(dist / step))
            p.setPen(Qt.NoPen)
            for i in range(n + 1):
                t = i / float(n)
                c = QPointF(a.x() + (b.x() - a.x()) * t, a.y() + (b.y() - a.y()) * t)
                g = QRadialGradient(c, size / 2)
                inner = QColor(col)
                g.setColorAt(0, inner)
                g.setColorAt(hard, inner)
                outer = QColor(col)
                outer.setAlpha(0)
                g.setColorAt(1, outer)
                p.setBrush(QBrush(g))
                p.drawEllipse(c, size / 2, size / 2)
        p.end()
        self.update()

    def heal_requested(self, mask):
        """Substituído pelo Editor (executa a remoção de objetos em segundo plano)."""
        L = self.doc.begin_pixel_edit("Reparar")
        L.set_float(smart.repair(L.float(), mask))
        self.doc.changed()

    def _commit_stroke(self):
        buf = buffer_to_np(self._buffer)
        mode = self._buffer_mode
        self._buffer = None
        self._buffer_mode = None
        if mode == "mask":
            L = self.doc.begin_mask_edit("Pintar máscara")
            a = buf[..., 3] * (self.opts["opacity"] / 100.0)
            if self.selection is not None:
                a = a * self.selection
            m = L.mask.astype(np.float32) / 255.0
            m = m + (1 - m) * a if getattr(self, "_mask_reveal", False) else m * (1 - a)
            L.mask = np.clip(m * 255 + 0.5, 0, 255).astype(np.uint8)
            self.doc.changed()
            return
        if mode == "heal":
            mask = buf[..., 3]
            if self.selection is not None:
                mask = mask * self.selection
            if mask.max() < 0.3:
                return
            self.heal_requested(mask)
            return
        else:
            L = self.doc.begin_pixel_edit("Pincel" if mode == "paint" else "Borracha")
            stamp(L.pixels, buf, self.opts["opacity"] / 100.0, mode, self.selection)
        self.doc.changed()

    # ------------------------------------------------------------ outras ferramentas
    def composite_color(self, ip):
        x, y = int(ip.x()), int(ip.y())
        if not (0 <= x < self.doc.width and 0 <= y < self.doc.height):
            return None
        col = np.zeros(4, np.float32)
        for L in self.doc.layers:
            if L.visible:
                px = (L.pixels[y, x].astype(np.float32) / 255.0)[None, None]
                if L.mask is not None:
                    px[..., 3] *= L.mask[y, x] / 255.0
                col = composite_over(px, col[None, None], L.opacity, L.blend)[0, 0]
        return QColor.fromRgbF(*[float(min(1, max(0, v))) for v in col[:3]])

    def pick(self, ip):
        c = self.composite_color(ip)
        if c is not None:
            self.fg = c
            self.colorPicked.emit(c)

    def flood_fill(self, ip):
        L = self.doc.current
        if L.locked:
            return
        x, y = ip.x(), ip.y()
        if not (0 <= x < self.doc.width and 0 <= y < self.doc.height):
            return
        if self.selection is not None and self.selection[int(y), int(x)] > 0.5 and self.opts["tolerance"] >= 100:
            m = self.selection
        else:
            m = smart.magic_wand(L.float(), x, y, self.opts["tolerance"] / 100.0, self.opts["contiguous"])
            if self.selection is not None:
                m = m * self.selection
        self.fill_mask(m, self.fg, "Preencher")

    def fill_mask(self, mask, color, label="Preencher"):
        L = self.doc.begin_pixel_edit(label)
        buf = np.zeros((self.doc.height, self.doc.width, 4), np.float32)
        buf[..., 0], buf[..., 1], buf[..., 2] = color.redF(), color.greenF(), color.blueF()
        buf[..., 3] = mask
        stamp(L.pixels, buf, self.opts["opacity"] / 100.0)
        self.doc.changed()

    def move_layer(self, dx, dy):
        L = self.doc.begin_pixel_edit("Mover")
        src = L.pixels
        out = np.zeros_like(src)
        h, w = src.shape[:2]
        sx0, sy0 = max(0, -dx), max(0, -dy)
        dx0, dy0 = max(0, dx), max(0, dy)
        cw, ch = w - abs(dx), h - abs(dy)
        if cw > 0 and ch > 0:
            out[dy0:dy0 + ch, dx0:dx0 + cw] = src[sy0:sy0 + ch, sx0:sx0 + cw]
        L.pixels = out
        if self.selection is not None:
            self.set_selection(np.roll(np.roll(self.selection, dy, 0), dx, 1))
        self.doc.changed()

    def gradient(self, a, b):
        buf = new_buffer(self.doc.width, self.doc.height)
        p = QPainter(buf)
        if self.opts["gradient"] == "radial":
            from PyQt5.QtGui import QRadialGradient
            g = QRadialGradient(a, math.hypot(b.x() - a.x(), b.y() - a.y()))
        else:
            g = QLinearGradient(a, b)
        g.setColorAt(0, self.fg)
        end = QColor(self.bg)
        if self.opts.get("gradient_transparent", False):
            end = QColor(self.fg)
            end.setAlpha(0)
        g.setColorAt(1, end)
        p.fillRect(buf.rect(), QBrush(g))
        p.end()
        L = self.doc.begin_pixel_edit("Gradiente")
        stamp(L.pixels, buffer_to_np(buf), self.opts["opacity"] / 100.0, mask=self.selection)
        self.doc.changed()

    def _shape_path(self, a, b):
        r = QRectF(a, b).normalized()
        path = QPainterPath()
        kind = self.opts["shape"]
        if kind == "rect":
            path.addRect(r)
        elif kind == "rounded":
            rad = min(r.width(), r.height()) * 0.18
            path.addRoundedRect(r, rad, rad)
        elif kind == "ellipse":
            path.addEllipse(r)
        elif kind == "triangle":
            path.addPolygon(QPolygonF([QPointF(r.center().x(), r.top()), r.bottomRight(), r.bottomLeft()]))
            path.closeSubpath()
        elif kind == "star":
            pts = []
            for i in range(10):
                rr = 0.5 if i % 2 == 0 else 0.2
                ang = -math.pi / 2 + i * math.pi / 5
                pts.append(QPointF(r.center().x() + rr * r.width() * math.cos(ang),
                                   r.center().y() + rr * r.height() * math.sin(ang) * 1.05))
            path.addPolygon(QPolygonF(pts))
            path.closeSubpath()
        elif kind in ("line", "arrow"):
            path.moveTo(a)
            path.lineTo(b)
            if kind == "arrow":
                ang = math.atan2(b.y() - a.y(), b.x() - a.x())
                L = max(12, self.opts["size"] * 1.5)
                for s in (-0.45, 0.45):
                    path.moveTo(b)
                    path.lineTo(b.x() - L * math.cos(ang + s), b.y() - L * math.sin(ang + s))
        return path

    def _render_shape(self, a, b):
        buf = new_buffer(self.doc.width, self.doc.height)
        p = QPainter(buf)
        p.setRenderHint(QPainter.Antialiasing)
        path = self._shape_path(a, b)
        kind = self.opts["shape"]
        if kind in ("line", "arrow"):
            p.setPen(QPen(self.fg, max(1, self.opts["size"] / 4), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPath(path)
        else:
            if self.opts["shape_fill"]:
                p.fillPath(path, self.fg)
            sw = self.opts["shape_stroke"]
            if sw > 0 or not self.opts["shape_fill"]:
                p.setPen(QPen(self.bg if self.opts["shape_fill"] else self.fg, max(sw, 2), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                p.drawPath(path)
        p.end()
        return buf

    def _shape_preview(self):
        a, b = self._drag_rect
        self._buffer = self._render_shape(a, b)
        self._buffer_mode = "overlay"

    def _commit_shape(self, a, b):
        buf = buffer_to_np(self._render_shape(a, b))
        names = {"rect": "Retângulo", "rounded": "Retângulo arredondado", "ellipse": "Elipse",
                 "triangle": "Triângulo", "star": "Estrela", "line": "Linha", "arrow": "Seta"}
        L = self.doc.add_layer(name=names.get(self.opts["shape"], "Forma"))
        stamp(L.pixels, buf, self.opts["opacity"] / 100.0)
        self.doc.changed()

    def place_text(self, x, y, text, font, color):
        buf = new_buffer(self.doc.width, self.doc.height)
        p = QPainter(buf)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.setFont(font)
        p.setPen(color)
        fm = p.fontMetrics()
        yy = y + fm.ascent()
        for line in text.split("\n"):
            p.drawText(QPointF(x, yy), line)
            yy += fm.lineSpacing()
        p.end()
        L = self.doc.add_layer(name="Texto: " + text.split("\n")[0][:20])
        stamp(L.pixels, buffer_to_np(buf), 1.0)
        self.doc.changed()

    def apply_crop(self):
        if self.crop_rect is None:
            return
        x0, y0, x1, y1 = self.crop_rect
        self.crop_rect = None
        self.cropPending.emit(False)
        self.doc.crop(x0, y0, x1, y1)
        self.set_selection(None)
        self.fit()


accel.install_render(Canvas)
