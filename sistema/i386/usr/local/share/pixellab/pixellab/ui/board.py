"""Modo Quadro: tela infinita com notas, formas, textos, imagens, conectores e desenho livre."""
import base64
import json
import math
import os
import time

from PyQt5.QtCore import Qt, QPointF, QRectF, QSizeF, QBuffer, QByteArray, QIODevice, QTimer, pyqtSignal, QLineF
from PyQt5.QtGui import (QColor, QPen, QBrush, QPainter, QPainterPath, QFont, QPixmap, QImage,
                         QPolygonF, QTransform, QTextCursor, QTextOption, QKeySequence)
from PyQt5.QtWidgets import (QWidget, QHBoxLayout, QVBoxLayout, QGraphicsView, QGraphicsScene,
                             QGraphicsItem, QGraphicsRectItem, QGraphicsTextItem, QGraphicsPathItem,
                             QGraphicsPixmapItem, QGraphicsDropShadowEffect, QToolButton, QButtonGroup,
                             QFrame, QLabel, QMenu, QListWidget, QListWidgetItem, QPushButton,
                             QFileDialog, QColorDialog, QSpinBox, QInputDialog, QMessageBox,
                             QApplication, QGridLayout, QWidgetAction, QStyleOptionGraphicsItem, QStyle)

from ..core.paths import data_dir
from . import theme, accel
from .common import tool_button, section_label
from .widgets import Splitter, FlowBar

NOTE_COLORS = ["#fff59d", "#ffcc80", "#f8bbd0", "#c5e1a5", "#b3e5fc", "#d1c4e9", "#ffffff"]
SHAPES = [("rect", "Retângulo"), ("rounded", "Arredondado"), ("ellipse", "Elipse"), ("triangle", "Triângulo"),
          ("diamond", "Losango"), ("hexagon", "Hexágono"), ("star", "Estrela"), ("arrow", "Seta"),
          ("speech", "Balão de fala"), ("cloud", "Nuvem"), ("heart", "Coração"), ("cylinder", "Cilindro")]
HANDLE = 10


def shape_path(kind, r):
    p = QPainterPath()
    x, y, w, h = r.x(), r.y(), r.width(), r.height()
    cx, cy = r.center().x(), r.center().y()
    if kind == "rect":
        p.addRect(r)
    elif kind == "rounded":
        rad = min(w, h) * 0.18
        p.addRoundedRect(r, rad, rad)
    elif kind == "ellipse":
        p.addEllipse(r)
    elif kind == "triangle":
        p.addPolygon(QPolygonF([QPointF(cx, y), QPointF(x + w, y + h), QPointF(x, y + h)]))
        p.closeSubpath()
    elif kind == "diamond":
        p.addPolygon(QPolygonF([QPointF(cx, y), QPointF(x + w, cy), QPointF(cx, y + h), QPointF(x, cy)]))
        p.closeSubpath()
    elif kind == "hexagon":
        k = w * 0.25
        p.addPolygon(QPolygonF([QPointF(x + k, y), QPointF(x + w - k, y), QPointF(x + w, cy),
                                QPointF(x + w - k, y + h), QPointF(x + k, y + h), QPointF(x, cy)]))
        p.closeSubpath()
    elif kind == "star":
        pts = []
        for i in range(10):
            rr = 0.5 if i % 2 == 0 else 0.21
            a = -math.pi / 2 + i * math.pi / 5
            pts.append(QPointF(cx + rr * w * math.cos(a), cy + rr * h * math.sin(a) * 1.05 + h * 0.03))
        p.addPolygon(QPolygonF(pts))
        p.closeSubpath()
    elif kind == "arrow":
        t = h * 0.3
        hx = x + w * 0.65
        p.addPolygon(QPolygonF([QPointF(x, cy - t / 2), QPointF(hx, cy - t / 2), QPointF(hx, y), QPointF(x + w, cy),
                                QPointF(hx, y + h), QPointF(hx, cy + t / 2), QPointF(x, cy + t / 2)]))
        p.closeSubpath()
    elif kind == "speech":
        body = QRectF(x, y, w, h * 0.78)
        rad = min(w, h) * 0.15
        p.addRoundedRect(body, rad, rad)
        tail = QPainterPath()
        tail.addPolygon(QPolygonF([QPointF(x + w * 0.22, y + h * 0.7), QPointF(x + w * 0.18, y + h),
                                   QPointF(x + w * 0.42, y + h * 0.7)]))
        p = p.united(tail)
    elif kind == "cloud":
        for (ax, ay, aw, ah) in ((0.05, 0.35, 0.4, 0.5), (0.25, 0.1, 0.45, 0.6), (0.5, 0.25, 0.45, 0.55),
                                 (0.3, 0.45, 0.45, 0.5), (0.0, 0.5, 0.35, 0.4), (0.62, 0.5, 0.38, 0.42)):
            q = QPainterPath()
            q.addEllipse(QRectF(x + ax * w, y + ay * h, aw * w, ah * h))
            p = p.united(q)
    elif kind == "heart":
        p.moveTo(cx, y + h * 0.3)
        p.cubicTo(cx, y, x, y, x, y + h * 0.32)
        p.cubicTo(x, y + h * 0.6, cx, y + h * 0.78, cx, y + h)
        p.cubicTo(cx, y + h * 0.78, x + w, y + h * 0.6, x + w, y + h * 0.32)
        p.cubicTo(x + w, y, cx, y, cx, y + h * 0.3)
    elif kind == "cylinder":
        e = h * 0.18
        p.moveTo(x, y + e / 2)
        p.lineTo(x, y + h - e / 2)
        p.arcTo(QRectF(x, y + h - e, w, e), 180, 180)
        p.lineTo(x + w, y + e / 2)
        p.arcTo(QRectF(x, y, w, e), 0, 180)
        p.addEllipse(QRectF(x, y, w, e))
    else:
        p.addRect(r)
    return p


class ResizableMixin:
    """Alça de redimensionamento no canto inferior direito."""

    def init_resize(self):
        self._resizing = None
        self.setAcceptHoverEvents(True)

    def handle_rect(self):
        r = self.boundingRect()
        return QRectF(r.right() - HANDLE, r.bottom() - HANDLE, HANDLE, HANDLE)

    def paint_handle(self, painter):
        if self.isSelected():
            painter.setPen(QPen(QColor(theme.ACCENT), 1.5, Qt.DashLine))
            painter.setBrush(Qt.NoBrush)
            painter.drawRect(self.boundingRect().adjusted(1, 1, -1, -1))
            painter.setPen(QPen(QColor("white"), 1))
            painter.setBrush(QColor(theme.ACCENT))
            painter.drawRoundedRect(self.handle_rect(), 3, 3)

    def resize_press(self, event):
        if self.isSelected() and self.handle_rect().adjusted(-4, -4, 4, 4).contains(event.pos()):
            self._resizing = (event.pos(), QSizeF(self.size))
            event.accept()
            return True
        return False

    def resize_move(self, event):
        if self._resizing:
            p0, s0 = self._resizing
            d = event.pos() - p0
            w, h = max(30, s0.width() + d.x()), max(24, s0.height() + d.y())
            if event.modifiers() & Qt.ShiftModifier:
                k = max(w / s0.width(), h / s0.height())
                w, h = s0.width() * k, s0.height() * k
            self.set_size(QSizeF(w, h))
            return True
        return False

    def resize_release(self, event):
        if self._resizing:
            self._resizing = None
            if self.scene():
                self.scene().changed_by_user()
            return True
        return False

    def hoverMoveEvent(self, event):
        if self.isSelected() and self.handle_rect().adjusted(-4, -4, 4, 4).contains(event.pos()):
            self.setCursor(Qt.SizeFDiagCursor)
        else:
            self.setCursor(Qt.ArrowCursor)
        super().hoverMoveEvent(event)


class EditableText(QGraphicsTextItem):
    def __init__(self, text, parent, align=Qt.AlignCenter):
        super().__init__(text, parent)
        self.setTextInteractionFlags(Qt.NoTextInteraction)
        opt = QTextOption(align)
        opt.setWrapMode(QTextOption.WordWrap)
        self.document().setDefaultTextOption(opt)
        self.document().contentsChanged.connect(self._recenter)

    def _recenter(self):
        p = self.parentItem()
        if p is not None and hasattr(p, "layout_text"):
            p.layout_text()

    def start_edit(self):
        self.setTextInteractionFlags(Qt.TextEditorInteraction)
        self.setFocus(Qt.MouseFocusReason)
        c = self.textCursor()
        c.select(QTextCursor.Document)
        self.setTextCursor(c)

    def focusOutEvent(self, e):
        self.setTextInteractionFlags(Qt.NoTextInteraction)
        c = self.textCursor()
        c.clearSelection()
        self.setTextCursor(c)
        super().focusOutEvent(e)
        if self.scene():
            self.scene().changed_by_user()


class BoxItem(ResizableMixin, QGraphicsItem):
    """Nota adesiva ou forma (com texto interno)."""
    kind_name = "box"

    def __init__(self, kind="note", size=(200, 200), fill="#fff59d", stroke="#00000000", stroke_w=0,
                 text="", font_size=16, text_color="#1d1d24"):
        QGraphicsItem.__init__(self)
        self.init_resize()
        self.kind = kind
        self.size = QSizeF(*size)
        self.fill = QColor(fill)
        self.stroke = QColor(stroke)
        self.stroke_w = stroke_w
        self.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable |
                      QGraphicsItem.ItemSendsGeometryChanges)
        self.label = EditableText(text, self)
        self.label.setDefaultTextColor(QColor(text_color))
        f = QFont()
        f.setPointSize(font_size)
        if kind == "note":
            f.setFamily("Sans Serif")
        self.label.setFont(f)
        if kind == "note":
            sh = QGraphicsDropShadowEffect()
            sh.setBlurRadius(18)
            sh.setOffset(0, 4)
            sh.setColor(QColor(0, 0, 0, 70))
            self.setGraphicsEffect(sh)
        self.layout_text()

    def boundingRect(self):
        m = self.stroke_w / 2.0 + 1
        return QRectF(-m, -m, self.size.width() + 2 * m, self.size.height() + 2 * m)

    def shape_rect(self):
        return QRectF(0, 0, self.size.width(), self.size.height())

    def path(self):
        if self.kind == "note":
            p = QPainterPath()
            p.addRoundedRect(self.shape_rect(), 4, 4)
            return p
        return shape_path(self.kind, self.shape_rect())

    def shape(self):
        p = QPainterPath()
        p.addRect(self.boundingRect())
        return p

    def set_size(self, s):
        self.prepareGeometryChange()
        self.size = s
        self.layout_text()
        self.update()
        if self.scene():
            self.scene().update_connectors()

    def layout_text(self):
        r = self.shape_rect()
        pad = 14 if self.kind == "note" else r.width() * 0.12
        self.label.setTextWidth(max(20, r.width() - 2 * pad))
        h = self.label.boundingRect().height()
        if self.kind == "note":
            self.label.setPos(pad, pad)
        else:
            self.label.setPos(pad, (r.height() - h) / 2)

    def paint(self, painter, option, widget=None):
        painter.setRenderHint(QPainter.Antialiasing)
        if self.stroke_w > 0 and self.stroke.alpha() > 0:
            painter.setPen(QPen(self.stroke, self.stroke_w))
        else:
            painter.setPen(Qt.NoPen)
        painter.setBrush(self.fill)
        painter.drawPath(self.path())
        self.paint_handle(painter)

    def mousePressEvent(self, e):
        if not self.resize_press(e):
            super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if not self.resize_move(e):
            super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if not self.resize_release(e):
            super().mouseReleaseEvent(e)

    def mouseDoubleClickEvent(self, e):
        self.label.start_edit()

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionHasChanged and self.scene():
            self.scene().update_connectors()
        return super().itemChange(change, value)

    def to_dict(self):
        return {"type": "box", "kind": self.kind, "x": self.pos().x(), "y": self.pos().y(), "z": self.zValue(),
                "w": self.size.width(), "h": self.size.height(), "fill": self.fill.name(QColor.HexArgb),
                "stroke": self.stroke.name(QColor.HexArgb), "stroke_w": self.stroke_w,
                "text": self.label.toPlainText(), "font": self.label.font().pointSize(),
                "text_color": self.label.defaultTextColor().name(), "rot": self.rotation()}

    @classmethod
    def from_dict(cls, d):
        it = cls(d["kind"], (d["w"], d["h"]), d["fill"], d.get("stroke", "#00000000"), d.get("stroke_w", 0),
                 d.get("text", ""), d.get("font", 16), d.get("text_color", "#1d1d24"))
        it.setPos(d["x"], d["y"])
        it.setZValue(d.get("z", 0))
        it.setTransformOriginPoint(it.shape_rect().center())
        it.setRotation(d.get("rot", 0))
        return it


class TextItem(QGraphicsTextItem):
    def __init__(self, text="Texto", size=22, color="#1d1d24", bold=False):
        super().__init__(text)
        self.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable | QGraphicsItem.ItemSendsGeometryChanges)
        f = QFont()
        f.setPointSize(size)
        f.setBold(bold)
        self.setFont(f)
        self.setDefaultTextColor(QColor(color))
        self.setTextWidth(-1)

    def mouseDoubleClickEvent(self, e):
        self.setTextInteractionFlags(Qt.TextEditorInteraction)
        self.setFocus(Qt.MouseFocusReason)
        super().mouseDoubleClickEvent(e)

    def focusOutEvent(self, e):
        self.setTextInteractionFlags(Qt.NoTextInteraction)
        super().focusOutEvent(e)
        if self.scene():
            if not self.toPlainText().strip():
                self.scene().removeItem(self)
            else:
                self.scene().changed_by_user()

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionHasChanged and self.scene():
            self.scene().update_connectors()
        return super().itemChange(change, value)

    def to_dict(self):
        return {"type": "text", "x": self.pos().x(), "y": self.pos().y(), "z": self.zValue(),
                "text": self.toPlainText(), "size": self.font().pointSize(), "bold": self.font().bold(),
                "color": self.defaultTextColor().name(), "rot": self.rotation()}

    @classmethod
    def from_dict(cls, d):
        it = cls(d["text"], d.get("size", 22), d.get("color", "#1d1d24"), d.get("bold", False))
        it.setPos(d["x"], d["y"])
        it.setZValue(d.get("z", 0))
        it.setRotation(d.get("rot", 0))
        return it


class ImageItem(ResizableMixin, QGraphicsItem):
    def __init__(self, image, size=None):
        QGraphicsItem.__init__(self)
        self.init_resize()
        self.image = image if isinstance(image, QImage) else QImage(image)
        w, h = self.image.width(), self.image.height()
        if size is None:
            k = min(1.0, 480.0 / max(w, h, 1))
            size = (w * k, h * k)
        self.size = QSizeF(*size)
        self.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable | QGraphicsItem.ItemSendsGeometryChanges)
        sh = QGraphicsDropShadowEffect()
        sh.setBlurRadius(16)
        sh.setOffset(0, 3)
        sh.setColor(QColor(0, 0, 0, 60))
        self.setGraphicsEffect(sh)

    def boundingRect(self):
        return QRectF(0, 0, self.size.width(), self.size.height())

    def set_size(self, s):
        self.prepareGeometryChange()
        self.size = s
        self.update()
        if self.scene():
            self.scene().update_connectors()

    def paint(self, painter, option, widget=None):
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.drawImage(self.boundingRect(), self.image)
        self.paint_handle(painter)

    def mousePressEvent(self, e):
        if not self.resize_press(e):
            super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if not self.resize_move(e):
            super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if not self.resize_release(e):
            super().mouseReleaseEvent(e)

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionHasChanged and self.scene():
            self.scene().update_connectors()
        return super().itemChange(change, value)

    def to_dict(self):
        ba = QByteArray()
        buf = QBuffer(ba)
        buf.open(QIODevice.WriteOnly)
        img = self.image
        if max(img.width(), img.height()) > 2400:
            img = img.scaled(2400, 2400, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        img.save(buf, "PNG")
        return {"type": "image", "x": self.pos().x(), "y": self.pos().y(), "z": self.zValue(),
                "w": self.size.width(), "h": self.size.height(), "rot": self.rotation(),
                "png": base64.b64encode(bytes(ba)).decode("ascii")}

    @classmethod
    def from_dict(cls, d):
        img = QImage()
        img.loadFromData(base64.b64decode(d["png"]), "PNG")
        it = cls(img, (d["w"], d["h"]))
        it.setPos(d["x"], d["y"])
        it.setZValue(d.get("z", 0))
        it.setRotation(d.get("rot", 0))
        return it


class PenItem(QGraphicsPathItem):
    def __init__(self, color="#1d1d24", width=4, highlighter=False):
        super().__init__()
        self.points = []
        self.color = QColor(color)
        self.width = width
        self.highlighter = highlighter
        c = QColor(self.color)
        if highlighter:
            c.setAlpha(110)
        self.setPen(QPen(c, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        self.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable)

    def add_point(self, p):
        self.points.append(p)
        self.rebuild()

    def rebuild(self):
        path = QPainterPath()
        pts = self.points
        if pts:
            path.moveTo(pts[0])
            # suavização com curvas quadráticas entre pontos médios
            for i in range(1, len(pts) - 1):
                mid = (pts[i] + pts[i + 1]) / 2
                path.quadTo(pts[i], mid)
            if len(pts) > 1:
                path.lineTo(pts[-1])
        self.setPath(path)

    def paint(self, painter, option, widget=None):
        painter.setRenderHint(QPainter.Antialiasing)
        o = QStyleOptionGraphicsItem(option)
        o.state &= ~QStyle.State_Selected  # sem o retângulo pontilhado padrão
        super().paint(painter, o, widget)
        if self.isSelected():
            painter.setPen(QPen(QColor(theme.ACCENT), 1, Qt.DashLine))
            painter.setBrush(Qt.NoBrush)
            painter.drawRect(self.boundingRect())

    def to_dict(self):
        return {"type": "pen", "x": self.pos().x(), "y": self.pos().y(), "z": self.zValue(),
                "color": self.color.name(), "width": self.width, "hl": self.highlighter,
                "pts": [[round(p.x(), 1), round(p.y(), 1)] for p in self.points]}

    @classmethod
    def from_dict(cls, d):
        it = cls(d["color"], d["width"], d.get("hl", False))
        it.points = [QPointF(x, y) for x, y in d["pts"]]
        it.rebuild()
        it.setPos(d["x"], d["y"])
        it.setZValue(d.get("z", 0))
        return it


class ConnectorItem(QGraphicsPathItem):
    def __init__(self, a, b, color="#5b5b6b", width=2.5, curved=True, arrow=True):
        super().__init__()
        self.a, self.b = a, b
        self.color = QColor(color)
        self.width = width
        self.curved = curved
        self.arrow = arrow
        self.setZValue(-1)
        self.setFlags(QGraphicsItem.ItemIsSelectable)
        self.setPen(QPen(self.color, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        self.update_path()

    @staticmethod
    def _edge(item, toward):
        r = item.sceneBoundingRect()
        c = r.center()
        d = toward - c
        if d.x() == 0 and d.y() == 0:
            return c
        sx = (r.width() / 2) / abs(d.x()) if d.x() else 1e9
        sy = (r.height() / 2) / abs(d.y()) if d.y() else 1e9
        s = min(sx, sy)
        return c + d * s

    def update_path(self):
        ca = self.a.sceneBoundingRect().center()
        cb = self.b.sceneBoundingRect().center()
        pa = self._edge(self.a, cb)
        pb = self._edge(self.b, ca)
        path = QPainterPath(pa)
        if self.curved:
            dx = (pb.x() - pa.x()) * 0.5
            path.cubicTo(QPointF(pa.x() + dx, pa.y()), QPointF(pb.x() - dx, pb.y()), pb)
        else:
            path.lineTo(pb)
        self._end = pb
        self.setPath(path)

    def boundingRect(self):
        return super().boundingRect().adjusted(-12, -12, 12, 12)

    def paint(self, painter, option, widget=None):
        painter.setRenderHint(QPainter.Antialiasing)
        pen = QPen(QColor(theme.ACCENT) if self.isSelected() else self.color, self.width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(self.path())
        if self.arrow:
            ang = self.path().angleAtPercent(1.0)
            a = math.radians(-ang)
            L = 10 + self.width * 2
            e = self._end
            pts = [e, QPointF(e.x() - L * math.cos(a - 0.45), e.y() - L * math.sin(a - 0.45)),
                   QPointF(e.x() - L * math.cos(a + 0.45), e.y() - L * math.sin(a + 0.45))]
            painter.setBrush(pen.color())
            painter.drawPolygon(QPolygonF(pts))

    def shape(self):
        from PyQt5.QtGui import QPainterPathStroker
        s = QPainterPathStroker()
        s.setWidth(12)
        return s.createStroke(self.path())


class BoardScene(QGraphicsScene):
    userChanged = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setSceneRect(-50000, -50000, 100000, 100000)
        self.connectors = []
        self.grid = True
        self._loading = False

    def changed_by_user(self):
        if not self._loading:
            self.userChanged.emit()

    def update_connectors(self):
        for c in list(self.connectors):
            if c.a.scene() is not self or c.b.scene() is not self:
                self.connectors.remove(c)
                if c.scene() is self:
                    self.removeItem(c)
            else:
                c.update_path()

    def drawBackground(self, painter, rect):
        c = theme.colors()
        dark = theme._current["name"] == "dark"
        painter.fillRect(rect, QColor("#1a1b20" if dark else "#fafafc"))
        if not self.grid:
            return
        step = 32
        x0 = int(math.floor(rect.left() / step)) * step
        y0 = int(math.floor(rect.top() / step)) * step
        painter.setPen(QPen(QColor(255, 255, 255, 34) if dark else QColor(0, 0, 0, 40), 2))
        lod = painter.worldTransform().m11()
        if lod < 0.35:
            step *= 4
            x0 = int(math.floor(rect.left() / step)) * step
            y0 = int(math.floor(rect.top() / step)) * step
        pts = []
        y = y0
        while y < rect.bottom():
            x = x0
            while x < rect.right():
                pts.append(QPointF(x, y))
                x += step
            y += step
            if len(pts) > 40000:
                break
        painter.drawPoints(QPolygonF(pts))

    # ---------------------------------------------------------- serialização
    def to_json(self):
        items = [i for i in self.items() if i.parentItem() is None and hasattr(i, "to_dict")]
        ids = {}
        out = []
        for n, it in enumerate(sorted(items, key=lambda i: i.zValue())):
            d = it.to_dict()
            d["id"] = n
            ids[id(it)] = n
            out.append(d)
        conns = []
        for c in self.connectors:
            if id(c.a) in ids and id(c.b) in ids:
                conns.append({"a": ids[id(c.a)], "b": ids[id(c.b)], "color": c.color.name(), "width": c.width,
                              "curved": c.curved, "arrow": c.arrow})
        return {"format": "pixellab-board", "version": 1, "items": out, "connectors": conns}

    def from_json(self, data):
        self._loading = True
        self.clear()
        self.connectors = []
        byid = {}
        for d in data.get("items", []):
            cls = {"box": BoxItem, "text": TextItem, "image": ImageItem, "pen": PenItem}.get(d["type"])
            if cls:
                it = cls.from_dict(d)
                self.addItem(it)
                byid[d.get("id")] = it
        for c in data.get("connectors", []):
            if c["a"] in byid and c["b"] in byid:
                self.add_connector(byid[c["a"]], byid[c["b"]], c.get("color", "#5b5b6b"), c.get("width", 2.5),
                                   c.get("curved", True), c.get("arrow", True))
        self._loading = False

    def add_connector(self, a, b, color="#5b5b6b", width=2.5, curved=True, arrow=True):
        c = ConnectorItem(a, b, color, width, curved, arrow)
        self.addItem(c)
        self.connectors.append(c)
        return c


class BoardView(QGraphicsView):
    def __init__(self, scene, mode):
        super().__init__(scene)
        self.mode = mode
        self.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
        self.setViewportUpdateMode(QGraphicsView.BoundingRectViewportUpdate)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setDragMode(QGraphicsView.RubberBandDrag)
        self.setAcceptDrops(True)
        vp = accel.gl_viewport()
        if vp is not None:          # desenho acelerado pela placa de vídeo
            self.setViewport(vp)
            self.setViewportUpdateMode(QGraphicsView.FullViewportUpdate)
        self._pan = None
        self._space = False
        self._pen = None
        self._conn_from = None
        self._temp_line = None
        self._move_start = None

    def wheelEvent(self, e):
        if not (e.modifiers() & Qt.ShiftModifier):
            f = 1.12 if e.angleDelta().y() > 0 else 1 / 1.12
            z = self.transform().m11() * f
            if 0.05 < z < 8:
                self.scale(f, f)
                self.mode.zoom_label()
        else:
            super().wheelEvent(e)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Space and not e.isAutoRepeat() and not self._editing():
            self._space = True
            self.setDragMode(QGraphicsView.ScrollHandDrag)
            return
        if e.key() in (Qt.Key_Delete, Qt.Key_Backspace) and not self._editing():
            self.mode.delete_selected()
            return
        super().keyPressEvent(e)

    def keyReleaseEvent(self, e):
        if e.key() == Qt.Key_Space and not e.isAutoRepeat() and self._space:
            self._space = False
            self.mode.apply_tool_mode()
            return
        super().keyReleaseEvent(e)

    def _editing(self):
        f = self.scene().focusItem()
        return isinstance(f, QGraphicsTextItem) and f.textInteractionFlags() & Qt.TextEditorInteraction

    def mousePressEvent(self, e):
        sp = self.mapToScene(e.pos())
        t = self.mode.tool
        if e.button() == Qt.MiddleButton:
            self._pan = (e.pos(), self.horizontalScrollBar().value(), self.verticalScrollBar().value())
            self.setCursor(Qt.ClosedHandCursor)
            return
        if e.button() == Qt.LeftButton and not self._space:
            if t in ("note", "shape", "text"):
                self.mode.create_at(sp)
                return
            if t in ("pen", "highlighter"):
                self._pen = PenItem(self.mode.pen_color.name(), self.mode.pen_width if t == "pen" else self.mode.pen_width * 4,
                                    t == "highlighter")
                self._pen.setZValue(self.mode.next_z())
                self.scene().addItem(self._pen)
                self._pen.add_point(sp)
                return
            if t == "eraser":
                self._erase_at(sp)
                self._pen = "erasing"
                return
            if t == "connector":
                it = self._target(sp)
                if it is not None:
                    self._conn_from = it
                    self._temp_line = self.scene().addLine(QLineF(it.sceneBoundingRect().center(), sp),
                                                           QPen(QColor(theme.ACCENT), 2, Qt.DashLine))
                return
        self._move_start = {it: it.pos() for it in self.scene().selectedItems()}
        super().mousePressEvent(e)
        self._move_start = {it: it.pos() for it in self.scene().selectedItems()}

    def _target(self, sp):
        for it in self.scene().items(sp):
            while it.parentItem() is not None:
                it = it.parentItem()
            if isinstance(it, (BoxItem, TextItem, ImageItem)):
                return it
        return None

    def _erase_at(self, sp):
        for it in self.scene().items(QRectF(sp.x() - 6, sp.y() - 6, 12, 12)):
            if isinstance(it, PenItem):
                self.scene().removeItem(it)

    def mouseMoveEvent(self, e):
        sp = self.mapToScene(e.pos())
        if self._pan:
            p0, h0, v0 = self._pan
            d = e.pos() - p0
            self.horizontalScrollBar().setValue(h0 - d.x())
            self.verticalScrollBar().setValue(v0 - d.y())
            return
        if self._pen == "erasing":
            self._erase_at(sp)
            return
        if isinstance(self._pen, PenItem):
            self._pen.add_point(sp)
            return
        if self._temp_line is not None:
            self._temp_line.setLine(QLineF(self._conn_from.sceneBoundingRect().center(), sp))
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        sp = self.mapToScene(e.pos())
        if self._pan:
            self._pan = None
            self.mode.apply_tool_mode()
            return
        if self._pen == "erasing":
            self._pen = None
            self.scene().changed_by_user()
            return
        if isinstance(self._pen, PenItem):
            if len(self._pen.points) < 2:
                self.scene().removeItem(self._pen)
            self._pen = None
            self.scene().changed_by_user()
            return
        if self._temp_line is not None:
            self.scene().removeItem(self._temp_line)
            self._temp_line = None
            tgt = self._target(sp)
            if tgt is not None and tgt is not self._conn_from:
                self.scene().add_connector(self._conn_from, tgt, self.mode.pen_color.name())
                self.scene().changed_by_user()
            self._conn_from = None
            return
        super().mouseReleaseEvent(e)
        if self._move_start:
            moved = any(it.pos() != p for it, p in self._move_start.items() if it.scene() is self.scene())
            if moved:
                self.scene().changed_by_user()
        self._move_start = None

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() or e.mimeData().hasImage() or e.mimeData().hasText():
            e.acceptProposedAction()

    def dragMoveEvent(self, e):
        e.acceptProposedAction()

    def dropEvent(self, e):
        sp = self.mapToScene(e.pos())
        md = e.mimeData()
        if md.hasUrls():
            for i, u in enumerate(md.urls()):
                img = QImage(u.toLocalFile())
                if img.isNull() and u.toLocalFile():
                    try:                                   # HEIC, RAW, PSD, SVG, PDF… pelo leitor do PixelLab
                        from ..core import formats, imaging
                        img = imaging.np_to_qimage(imaging.pil_to_np(formats.load(u.toLocalFile())))
                    except Exception:
                        continue
                if not img.isNull():
                    self.mode.add_image(img, sp + QPointF(30 * i, 30 * i))
        elif md.hasImage():
            self.mode.add_image(QImage(md.imageData()), sp)
        elif md.hasText():
            self.mode.add_text(md.text(), sp)


class BoardMode(QWidget):
    title = "Quadro"

    def __init__(self, main):
        super().__init__()
        self.main = main
        self.tool = "select"
        self.shape_kind = "rounded"
        self.note_color = NOTE_COLORS[0]
        self.pen_color = QColor("#1d1d24")
        self.pen_width = 4
        self.shape_fill = QColor("#b39dff")
        self._undo = []
        self._redo = []
        self._last_state = None
        self.board_path = None
        self._z = 1

        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.split = Splitter("board")
        lay.addWidget(self.split)

        # ---- lista de quadros
        side = QFrame()
        side.setObjectName("SideL")
        side.setMinimumWidth(140)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(8, 8, 8, 8)
        sl.addWidget(section_label("Meus quadros"))
        nb = QPushButton("  Novo quadro")
        nb.setIcon(theme.icon("plus", 18))
        nb.clicked.connect(self.new_board)
        sl.addWidget(nb)
        self.boards = QListWidget()
        self.boards.itemClicked.connect(lambda it: self.open_board(it.data(Qt.UserRole)))
        self.boards.itemDoubleClicked.connect(self.rename_board)
        self.boards.setContextMenuPolicy(Qt.CustomContextMenu)
        self.boards.customContextMenuRequested.connect(self._board_menu)
        sl.addWidget(self.boards, 1)
        hint = QLabel("Os quadros são salvos automaticamente. Duplo clique renomeia.")
        hint.setWordWrap(True)
        hint.setObjectName("Muted")
        sl.addWidget(hint)
        self.split.addWidget(side)

        center = QWidget()
        cv = QVBoxLayout(center)
        cv.setContentsMargins(0, 0, 0, 0)
        cv.setSpacing(0)

        # ---- barra de ferramentas
        bar = FlowBar()
        bl = bar.flow
        self.title_lab = QLabel("Quadro")
        self.title_lab.setObjectName("H2")
        bl.addWidget(self.title_lab)
        bl.addStretch(1)
        self.group = QButtonGroup(self)
        self.tool_btns = {}
        for tid, ic, tip in (("select", "select", "Selecionar e mover (V)"), ("hand", "hand", "Mover a visualização (H)"),
                             ("note", "note", "Nota adesiva (N)"), ("text", "text", "Texto (T)"),
                             ("shape", "shape", "Forma (S) — clique e segure para escolher"),
                             ("connector", "connector", "Conector: arraste de um item até outro (L)"),
                             ("pen", "pen", "Caneta (P)"), ("highlighter", "brush", "Marca-texto"),
                             ("eraser", "eraser", "Apagar traços")):
            b = tool_button(ic, tip, True, 20)
            b.clicked.connect(lambda _=False, t=tid: self.set_tool(t))
            self.group.addButton(b)
            self.tool_btns[tid] = b
            bl.addWidget(b)
        shape_menu = QMenu(self)
        wa = QWidgetAction(shape_menu)
        grid = QWidget()
        gl = QGridLayout(grid)
        for i, (k, n) in enumerate(SHAPES):
            sb = QToolButton()
            sb.setToolTip(n)
            sb.setIcon(self._shape_icon(k))
            sb.setIconSize(sb.iconSize() * 1.6)
            sb.clicked.connect(lambda _=False, k=k: (self._pick_shape(k), shape_menu.close()))
            gl.addWidget(sb, i // 4, i % 4)
        wa.setDefaultWidget(grid)
        shape_menu.addAction(wa)
        self.tool_btns["shape"].setMenu(shape_menu)
        self.tool_btns["shape"].setPopupMode(QToolButton.MenuButtonPopup)
        img = tool_button("image", "Inserir imagem…", size=20)
        img.clicked.connect(self.insert_image)
        bl.addWidget(img)
        bl.addSpacing(12)
        self.color_btn = QToolButton()
        self.color_btn.setFixedSize(28, 28)
        self.color_btn.setToolTip("Cor (caneta, conectores e itens selecionados)")
        self.color_btn.clicked.connect(self.choose_color)
        bl.addWidget(self.color_btn)
        self.notes_btn = QToolButton()
        self.notes_btn.setText("Notas ▾")
        nm = QMenu(self)
        for c in NOTE_COLORS:
            a = nm.addAction(self._swatch(c), "")
            a.triggered.connect(lambda _=False, c=c: self._note_color(c))
        self.notes_btn.setMenu(nm)
        self.notes_btn.setPopupMode(QToolButton.InstantPopup)
        self.notes_btn.setToolTip("Cor das notas")
        bl.addWidget(self.notes_btn)
        self.width_spin = QSpinBox()
        self.width_spin.setRange(1, 60)
        self.width_spin.setValue(self.pen_width)
        self.width_spin.setToolTip("Espessura do traço")
        self.width_spin.valueChanged.connect(lambda v: setattr(self, "pen_width", v))
        bl.addWidget(self.width_spin)
        bl.addStretch(1)
        for ic, tip, fn in (("undo", "Desfazer", self.undo), ("redo", "Refazer", self.redo),
                            ("minus", "Diminuir zoom", lambda: self.zoom(1 / 1.25)),
                            ("plus", "Aumentar zoom", lambda: self.zoom(1.25)),
                            ("fit", "Mostrar tudo", self.fit_all)):
            b = tool_button(ic, tip, size=18)
            b.clicked.connect(fn)
            bl.addWidget(b)
        self.zoom_lab = QLabel("100%")
        self.zoom_lab.setObjectName("Muted")
        bl.addWidget(self.zoom_lab)
        cv.addWidget(bar)

        self.scene = BoardScene()
        self.scene.userChanged.connect(self._user_changed)
        self.scene.selectionChanged.connect(self._sel_changed)
        self.view = BoardView(self.scene, self)
        cv.addWidget(self.view, 1)

        # barra de propriedades do item selecionado
        self.props = FlowBar()
        pl = self.props.flow
        self.props_lab = QLabel("")
        self.props_lab.setObjectName("Muted")
        pl.addWidget(self.props_lab)
        for txt, tip, fn in (("Preenchimento", "Cor de preenchimento", self.set_fill),
                             ("Contorno", "Cor e espessura do contorno", self.set_stroke),
                             ("Texto A+", "Aumentar fonte", lambda: self.font_step(2)),
                             ("A−", "Diminuir fonte", lambda: self.font_step(-2)),
                             ("Cor do texto", "Cor do texto", self.set_text_color),
                             ("Girar 15°", "Girar", lambda: self.rotate_sel(15)),
                             ("Trazer p/ frente", "Trazer para a frente", lambda: self.z_sel(True)),
                             ("Enviar p/ trás", "Enviar para trás", lambda: self.z_sel(False)),
                             ("Duplicar", "Duplicar (Ctrl+D)", self.duplicate_selected),
                             ("Excluir", "Excluir (Delete)", self.delete_selected)):
            b = QPushButton(txt)
            b.setToolTip(tip)
            b.clicked.connect(fn)
            pl.addWidget(b)
        pl.addStretch(1)
        self.props.setVisible(False)
        cv.addWidget(self.props)
        self.split.addWidget(center)
        self.split.setStretchFactor(1, 1)
        self.split.restore([210, 1200])

        self._autosave = QTimer(self)
        self._autosave.setSingleShot(True)
        self._autosave.timeout.connect(self.save_board)
        self._update_color_btn()
        self.set_tool("select")
        self.refresh_boards()
        if self.boards.count() == 0:
            self.new_board(sample=True)
        else:
            self.open_board(self.boards.item(0).data(Qt.UserRole))

    # ------------------------------------------------------------ util
    def _swatch(self, c):
        pm = QPixmap(28, 20)
        pm.fill(QColor(c))
        from PyQt5.QtGui import QIcon
        return QIcon(pm)

    def _shape_icon(self, kind):
        from PyQt5.QtGui import QIcon
        pm = QPixmap(48, 48)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(theme.colors()["text"]), 2))
        p.setBrush(QColor(theme.ACCENT).lighter(130))
        p.drawPath(shape_path(kind, QRectF(6, 8, 36, 32)))
        p.end()
        return QIcon(pm)

    def _pick_shape(self, k):
        self.shape_kind = k
        self.set_tool("shape")

    def _note_color(self, c):
        self.note_color = c
        for it in self.scene.selectedItems():
            if isinstance(it, BoxItem) and it.kind == "note":
                it.fill = QColor(c)
                it.update()
        self.scene.changed_by_user()

    def _update_color_btn(self):
        self.color_btn.setStyleSheet("background: %s; border-radius: 8px; border: 2px solid %s;"
                                     % (self.pen_color.name(), theme.colors()["border"]))

    def next_z(self):
        zs = [i.zValue() for i in self.scene.items() if i.parentItem() is None]
        return (max(zs) if zs else 0) + 1

    def zoom(self, f):
        self.view.scale(f, f)
        self.zoom_label()

    def zoom_label(self):
        self.zoom_lab.setText("%d%%" % round(self.view.transform().m11() * 100))

    def fit_all(self):
        r = self.scene.itemsBoundingRect()
        if r.isNull():
            self.view.resetTransform()
            self.view.centerOn(0, 0)
        else:
            self.view.fitInView(r.adjusted(-80, -80, 80, 80), Qt.KeepAspectRatio)
            if self.view.transform().m11() > 1.5:
                self.view.resetTransform()
                self.view.centerOn(r.center())
        self.zoom_label()

    # ------------------------------------------------------------ ferramentas
    def set_tool(self, t):
        self.tool = t
        self.tool_btns[t].setChecked(True)
        self.apply_tool_mode()

    def apply_tool_mode(self):
        t = self.tool
        if t == "hand":
            self.view.setDragMode(QGraphicsView.ScrollHandDrag)
        elif t == "select":
            self.view.setDragMode(QGraphicsView.RubberBandDrag)
            self.view.viewport().setCursor(Qt.ArrowCursor)
        else:
            self.view.setDragMode(QGraphicsView.NoDrag)
            self.view.viewport().setCursor(Qt.CrossCursor)

    def create_at(self, sp):
        if self.tool == "note":
            it = BoxItem("note", (200, 200), self.note_color, text="")
            it.setPos(sp - QPointF(100, 100))
        elif self.tool == "shape":
            fill = QColor(self.shape_fill)
            it = BoxItem(self.shape_kind, (180, 130 if self.shape_kind not in ("ellipse", "star", "heart", "hexagon") else 160),
                         fill.name(), "#00000000", 0, "", 15, "#1d1d24")
            it.setPos(sp - QPointF(it.size.width() / 2, it.size.height() / 2))
        else:
            it = TextItem("", 22, self.pen_color.name())
            it.setPos(sp)
        it.setZValue(self.next_z())
        self.scene.addItem(it)
        self.scene.clearSelection()
        it.setSelected(True)
        if isinstance(it, BoxItem):
            it.label.start_edit()
        else:
            it.setTextInteractionFlags(Qt.TextEditorInteraction)
            it.setFocus()
        self.set_tool("select")
        self.scene.changed_by_user()

    def add_image(self, img, pos=None):
        if img.isNull():
            return
        it = ImageItem(img)
        if pos is None:
            pos = self.view.mapToScene(self.view.viewport().rect().center())
        it.setPos(pos - QPointF(it.size.width() / 2, it.size.height() / 2))
        it.setZValue(self.next_z())
        self.scene.addItem(it)
        self.scene.clearSelection()
        it.setSelected(True)
        self.scene.changed_by_user()
        return it

    def add_array(self, arr):
        from ..core.imaging import np_to_qimage
        self.add_image(np_to_qimage(arr))
        self.main.switch_mode("board")
        self.main.toast("Imagem adicionada ao quadro")

    def add_text(self, text, pos):
        it = BoxItem("note", (220, 200), self.note_color, text=text)
        it.setPos(pos)
        it.setZValue(self.next_z())
        self.scene.addItem(it)
        self.scene.changed_by_user()

    def insert_image(self):
        from ..core import formats, imaging
        paths, _ = QFileDialog.getOpenFileNames(self, "Inserir imagem", self.main.last_dir(), formats.open_filter(False))
        for i, p in enumerate(paths):
            self.main.set_last_dir(p)
            c = self.view.mapToScene(self.view.viewport().rect().center())
            try:
                qi = imaging.np_to_qimage(imaging.pil_to_np(formats.load(p)))
            except Exception as e:
                QMessageBox.warning(self, "Inserir imagem", "Não foi possível abrir:\n%s" % e)
                continue
            self.add_image(qi, c + QPointF(40 * i, 40 * i))

    def choose_color(self):
        c = QColorDialog.getColor(self.pen_color, self, "Cor")
        if c.isValid():
            self.pen_color = c
            self._update_color_btn()
            sel = self.scene.selectedItems()
            for it in sel:
                if isinstance(it, PenItem):
                    it.color = c
                    it.setPen(QPen(c, it.width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                elif isinstance(it, ConnectorItem):
                    it.color = c
                    it.update()
                elif isinstance(it, TextItem):
                    it.setDefaultTextColor(c)
            if sel:
                self.scene.changed_by_user()

    # ------------------------------------------------------------ seleção
    def _sel_changed(self):
        try:
            sel = self.scene.selectedItems()
        except RuntimeError:
            return
        self.props.setVisible(bool(sel))
        if sel:
            self.props_lab.setText("%d item(ns) selecionado(s)" % len(sel))

    def _boxes(self):
        return [i for i in self.scene.selectedItems() if isinstance(i, BoxItem)]

    def set_fill(self):
        bx = self._boxes()
        if not bx:
            return
        c = QColorDialog.getColor(bx[0].fill, self, "Preenchimento", QColorDialog.ShowAlphaChannel)
        if c.isValid():
            for b in bx:
                b.fill = c
                b.update()
            self.shape_fill = c
            self.scene.changed_by_user()

    def set_stroke(self):
        bx = self._boxes()
        if not bx:
            return
        c = QColorDialog.getColor(bx[0].stroke if bx[0].stroke.alpha() else QColor("#1d1d24"), self, "Contorno")
        if not c.isValid():
            return
        w, ok = QInputDialog.getInt(self, "Contorno", "Espessura:", max(2, bx[0].stroke_w), 0, 40)
        if ok:
            for b in bx:
                b.prepareGeometryChange()
                b.stroke = c
                b.stroke_w = w
                b.update()
            self.scene.changed_by_user()

    def set_text_color(self):
        items = self.scene.selectedItems()
        if not items:
            return
        c = QColorDialog.getColor(QColor("#1d1d24"), self, "Cor do texto")
        if c.isValid():
            for it in items:
                if isinstance(it, BoxItem):
                    it.label.setDefaultTextColor(c)
                elif isinstance(it, TextItem):
                    it.setDefaultTextColor(c)
            self.scene.changed_by_user()

    def font_step(self, d):
        for it in self.scene.selectedItems():
            t = it.label if isinstance(it, BoxItem) else it if isinstance(it, TextItem) else None
            if t is not None:
                f = t.font()
                f.setPointSize(max(6, f.pointSize() + d))
                t.setFont(f)
                if isinstance(it, BoxItem):
                    it.layout_text()
        self.scene.changed_by_user()

    def rotate_sel(self, a):
        for it in self.scene.selectedItems():
            if isinstance(it, ConnectorItem):
                continue
            it.setTransformOriginPoint(it.boundingRect().center())
            it.setRotation((it.rotation() + a) % 360)
        self.scene.update_connectors()
        self.scene.changed_by_user()

    def z_sel(self, front):
        zs = [i.zValue() for i in self.scene.items() if i.parentItem() is None]
        for it in self.scene.selectedItems():
            it.setZValue((max(zs) + 1) if front else (min(zs) - 1))
        self.scene.changed_by_user()

    def delete_selected(self):
        sel = self.scene.selectedItems()
        if not sel:
            return
        for it in sel:
            if isinstance(it, ConnectorItem) and it in self.scene.connectors:
                self.scene.connectors.remove(it)
            if it.scene() is self.scene:
                self.scene.removeItem(it)
        self.scene.update_connectors()
        self.scene.changed_by_user()

    def duplicate_selected(self):
        sel = [i for i in self.scene.selectedItems() if hasattr(i, "to_dict")]
        if not sel:
            return
        self.scene.clearSelection()
        for it in sel:
            d = it.to_dict()
            d["x"] += 30
            d["y"] += 30
            cls = {"box": BoxItem, "text": TextItem, "image": ImageItem, "pen": PenItem}[d["type"]]
            n = cls.from_dict(d)
            n.setZValue(self.next_z())
            self.scene.addItem(n)
            n.setSelected(True)
        self.scene.changed_by_user()

    def select_all(self):
        for it in self.scene.items():
            if it.parentItem() is None:
                it.setSelected(True)

    def copy_selected(self):
        sel = [i.to_dict() for i in self.scene.selectedItems() if hasattr(i, "to_dict")]
        if sel:
            from PyQt5.QtCore import QMimeData
            md = QMimeData()
            md.setData("application/x-pixellab-board", json.dumps(sel).encode("utf-8"))
            QApplication.clipboard().setMimeData(md)

    def paste(self):
        md = QApplication.clipboard().mimeData()
        if md.hasFormat("application/x-pixellab-board"):
            items = json.loads(bytes(md.data("application/x-pixellab-board")).decode("utf-8"))
            self.scene.clearSelection()
            for d in items:
                d["x"] += 40
                d["y"] += 40
                cls = {"box": BoxItem, "text": TextItem, "image": ImageItem, "pen": PenItem}[d["type"]]
                n = cls.from_dict(d)
                n.setZValue(self.next_z())
                self.scene.addItem(n)
                n.setSelected(True)
            self.scene.changed_by_user()
        elif md.hasImage():
            self.add_image(QImage(md.imageData()))
        elif md.hasText():
            self.add_text(md.text(), self.view.mapToScene(self.view.viewport().rect().center()))

    # ------------------------------------------------------------ desfazer
    def _user_changed(self):
        state = json.dumps(self.scene.to_json())
        if self._last_state is not None and state != self._last_state:
            self._undo.append(self._last_state)
            if len(self._undo) > 60:
                self._undo.pop(0)
            self._redo.clear()
        self._last_state = state
        self._autosave.start(1200)

    def undo(self):
        if self._undo:
            self._redo.append(self._last_state)
            self._last_state = self._undo.pop()
            self.scene.from_json(json.loads(self._last_state))
            self._autosave.start(1200)

    def redo(self):
        if self._redo:
            self._undo.append(self._last_state)
            self._last_state = self._redo.pop()
            self.scene.from_json(json.loads(self._last_state))
            self._autosave.start(1200)

    # ------------------------------------------------------------ arquivos de quadro
    def boards_dir(self):
        p = os.path.join(data_dir(), "boards")
        os.makedirs(p, exist_ok=True)
        return p

    def refresh_boards(self):
        self.boards.clear()
        files = [os.path.join(self.boards_dir(), f) for f in os.listdir(self.boards_dir()) if f.endswith(".plboard")]
        files.sort(key=lambda f: -os.path.getmtime(f))
        for f in files:
            name = self._board_name(f)
            it = QListWidgetItem(theme.icon("board", 18), name)
            it.setData(Qt.UserRole, f)
            self.boards.addItem(it)
            if f == self.board_path:
                it.setSelected(True)

    def _board_name(self, f):
        try:
            with open(f, "r", encoding="utf-8") as fh:
                return json.load(fh).get("name") or os.path.basename(f)[:-8]
        except Exception:
            return os.path.basename(f)[:-8]

    def new_board(self, sample=False):
        self.save_board()
        name = "Quadro " + time.strftime("%d/%m %H:%M")
        path = os.path.join(self.boards_dir(), "quadro-%d.plboard" % int(time.time() * 1000))
        self.board_path = path
        self.board_name = name if not sample else "Bem-vindo ao Quadro"
        self.scene.from_json({})
        if sample:
            self._sample()
        self._undo, self._redo = [], []
        self._last_state = json.dumps(self.scene.to_json())
        self.save_board()
        self.refresh_boards()
        self.title_lab.setText(self.board_name)
        self.view.resetTransform()
        self.view.centerOn(250, 150)
        self.zoom_label()

    def _sample(self):
        a = BoxItem("note", (220, 200), NOTE_COLORS[0], text="Dê duplo clique para escrever numa nota ✍")
        a.setPos(0, 0)
        b = BoxItem("rounded", (220, 120), "#b39dff", text="Arraste imagens do seu computador para cá")
        b.setPos(360, 30)
        c = BoxItem("note", (220, 200), NOTE_COLORS[4], text="Use o conector para ligar ideias")
        c.setPos(360, 240)
        t = TextItem("Meu primeiro quadro", 30, "#7c5cff", True)
        t.setPos(0, -90)
        for i, it in enumerate((a, b, c, t)):
            it.setZValue(i + 1)
            self.scene.addItem(it)
        self.scene.add_connector(a, b, "#7c5cff")
        self.scene.add_connector(a, c, "#7c5cff")

    def open_board(self, path):
        if path == self.board_path:
            return
        self.save_board()
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            QMessageBox.warning(self, "Quadro", "Não foi possível abrir: %s" % e)
            return
        self.board_path = path
        self.board_name = data.get("name") or os.path.basename(path)
        self.scene.from_json(data)
        self._undo, self._redo = [], []
        self._last_state = json.dumps(self.scene.to_json())
        self.title_lab.setText(self.board_name)
        QTimer.singleShot(0, self.fit_all)

    def save_board(self):
        if not self.board_path:
            return
        data = self.scene.to_json()
        data["name"] = getattr(self, "board_name", "Quadro")
        tmp = self.board_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        os.replace(tmp, self.board_path)

    def rename_board(self, it):
        name, ok = QInputDialog.getText(self, "Renomear quadro", "Nome:", text=it.text())
        if ok and name.strip():
            path = it.data(Qt.UserRole)
            if path == self.board_path:
                self.board_name = name.strip()
                self.title_lab.setText(self.board_name)
                self.save_board()
            else:
                with open(path, "r", encoding="utf-8") as f:
                    d = json.load(f)
                d["name"] = name.strip()
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(d, f, ensure_ascii=False)
            it.setText(name.strip())

    def _board_menu(self, pos):
        it = self.boards.itemAt(pos)
        if not it:
            return
        m = QMenu(self)
        m.addAction("Renomear…", lambda: self.rename_board(it))
        m.addAction("Duplicar", lambda: self._dup_board(it.data(Qt.UserRole)))
        m.addAction("Excluir", lambda: self._del_board(it.data(Qt.UserRole)))
        m.exec_(self.boards.mapToGlobal(pos))

    def _dup_board(self, path):
        with open(path, "r", encoding="utf-8") as f:
            d = json.load(f)
        d["name"] = (d.get("name") or "Quadro") + " (cópia)"
        np_ = os.path.join(self.boards_dir(), "quadro-%d.plboard" % int(time.time() * 1000))
        with open(np_, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        self.refresh_boards()

    def _del_board(self, path):
        if QMessageBox.question(self, "Excluir quadro", "Excluir este quadro definitivamente?") != QMessageBox.Yes:
            return
        try:
            os.remove(path)
        except OSError:
            pass
        if path == self.board_path:
            self.board_path = None
            self.refresh_boards()
            if self.boards.count():
                self.open_board(self.boards.item(0).data(Qt.UserRole))
            else:
                self.new_board()
        else:
            self.refresh_boards()

    def import_board(self):
        p, _ = QFileDialog.getOpenFileName(self, "Importar quadro", self.main.last_dir(), "Quadro PixelLab (*.plboard)")
        if p:
            import shutil
            dst = os.path.join(self.boards_dir(), "quadro-%d.plboard" % int(time.time() * 1000))
            shutil.copy(p, dst)
            self.refresh_boards()
            self.open_board(dst)

    def export_board_file(self):
        self.save_board()
        p, _ = QFileDialog.getSaveFileName(self, "Exportar quadro", os.path.join(self.main.last_dir(), "quadro.plboard"),
                                           "Quadro PixelLab (*.plboard)")
        if p:
            import shutil
            shutil.copy(self.board_path, p)
            self.main.toast("Quadro exportado")

    def render_image(self, scale=2.0):
        self.scene.clearSelection()
        r = self.scene.itemsBoundingRect().adjusted(-40, -40, 40, 40)
        if r.isNull():
            return None
        k = min(scale, 8000.0 / max(r.width(), r.height()))
        img = QImage(int(r.width() * k), int(r.height() * k), QImage.Format_ARGB32_Premultiplied)
        img.fill(QColor("#fafafc") if theme._current["name"] != "dark" else QColor("#1a1b20"))
        p = QPainter(img)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
        g = self.scene.grid
        self.scene.grid = False
        self.scene.render(p, QRectF(img.rect()), r)
        self.scene.grid = g
        p.end()
        return img

    def export_png(self):
        img = self.render_image()
        if img is None:
            return
        p, _ = QFileDialog.getSaveFileName(self, "Exportar imagem", os.path.join(self.main.last_dir(), "quadro.png"),
                                           "PNG (*.png);;JPEG (*.jpg);;WebP (*.webp);;TIFF (*.tif)")
        if p:
            from ..core import imaging
            if "." not in os.path.basename(p):
                p += ".png"
            imaging.save_image(imaging.qimage_to_np(img), p)
            self.main.toast("Quadro exportado como imagem")

    def export_svg(self):
        """Exporta o quadro como SVG vetorial (QtSvg) — formas, textos e conectores continuam vetoriais."""
        p, _ = QFileDialog.getSaveFileName(self, "Exportar SVG", os.path.join(self.main.last_dir(), "quadro.svg"), "SVG (*.svg)")
        if not p:
            return
        if not p.lower().endswith(".svg"):
            p += ".svg"
        self.scene.clearSelection()
        r = self.scene.itemsBoundingRect().adjusted(-40, -40, 40, 40)
        try:
            from PyQt5.QtSvg import QSvgGenerator
        except ImportError:
            # sem QtSvg: vetoriza a imagem do quadro
            from ..core import vectorize
            from ..core.imaging import qimage_to_np
            img = self.render_image(1.0)
            with open(p, "w", encoding="utf-8") as f:
                f.write(vectorize.svg_of(qimage_to_np(img), mode="color", colors=32, detail=85))
            self.main.toast("SVG exportado (vetorizado a partir da imagem)")
            return
        gen = QSvgGenerator()
        gen.setFileName(p)
        gen.setSize(r.size().toSize())
        gen.setViewBox(QRectF(0, 0, r.width(), r.height()))
        gen.setTitle(getattr(self, "board_name", "Quadro"))
        gen.setDescription("Criado com PixelLab")
        painter = QPainter(gen)
        g = self.scene.grid
        self.scene.grid = False
        self.scene.render(painter, QRectF(0, 0, r.width(), r.height()), r)
        self.scene.grid = g
        painter.end()
        self.main.toast("Quadro exportado como SVG vetorial")

    def export_pdf(self):
        try:
            from PyQt5.QtPrintSupport import QPrinter
        except ImportError:
            QMessageBox.information(self, "PDF", "O módulo de impressão do Qt (QtPrintSupport) não está instalado.")
            return
        p, _ = QFileDialog.getSaveFileName(self, "Exportar PDF", os.path.join(self.main.last_dir(), "quadro.pdf"), "PDF (*.pdf)")
        if not p:
            return
        self.scene.clearSelection()
        r = self.scene.itemsBoundingRect().adjusted(-40, -40, 40, 40)
        pr = QPrinter(QPrinter.HighResolution)
        pr.setOutputFormat(QPrinter.PdfFormat)
        pr.setOutputFileName(p)
        from PyQt5.QtGui import QPageSize
        from PyQt5.QtCore import QSizeF as _S
        pr.setPageSize(QPageSize(_S(r.width(), r.height()), QPageSize.Point))
        pr.setFullPage(True)
        painter = QPainter(pr)
        g = self.scene.grid
        self.scene.grid = False
        self.scene.render(painter, QRectF(), r)
        self.scene.grid = g
        painter.end()
        self.main.toast("PDF exportado")

    def to_editor(self):
        img = self.render_image(1.5)
        if img is not None:
            from ..core.imaging import qimage_to_np
            self.main.editor.open_array(qimage_to_np(img), self.board_name)
            self.main.switch_mode("editor")

    def execute_actions(self, acts, report=None):
        for a in acts:
            k = a.get("action")
            if k == "note":
                c = self.view.mapToScene(self.view.viewport().rect().center())
                self.add_text(a.get("text", ""), c - QPointF(110, 100))
            elif k == "generate":
                self.main.dispatch_global(a)
            elif k == "tool" and a.get("name") in ("undo", "redo"):
                (self.undo if a["name"] == "undo" else self.redo)()
            elif k == "tool" and a.get("name") == "export":
                self.export_png()
            else:
                self.main.toast("No Quadro, peça notas (“nota: …”) ou imagens (“crie uma imagem de …”)")
        if report:
            report()

    # ------------------------------------------------------------ menus
    def build_menus(self, menubar):
        m = self.main
        f = menubar.addMenu("&Arquivo")
        m.act(f, "Novo quadro", self.new_board, "Ctrl+N", "plus")
        m.act(f, "Importar quadro…", self.import_board, "Ctrl+O", "open")
        m.act(f, "Exportar quadro (.plboard)…", self.export_board_file, "Ctrl+Shift+S", "save")
        f.addSeparator()
        m.act(f, "Inserir imagem…", self.insert_image, "Ctrl+Shift+I", "image")
        m.act(f, "Exportar como imagem…", self.export_png, "Ctrl+E", "export")
        m.act(f, "Exportar como PDF…", self.export_pdf, "Ctrl+P")
        m.act(f, "Exportar como SVG (vetorial)…", self.export_svg, None, "pen")
        m.act(f, "Abrir no Editor", self.to_editor, None, "editor")
        f.addSeparator()
        m.act(f, "Sair", m.close, "Ctrl+Q")
        e = menubar.addMenu("&Editar")
        m.act(e, "Desfazer", self.undo, "Ctrl+Z", "undo")
        m.act(e, "Refazer", self.redo, "Ctrl+Shift+Z", "redo")
        e.addSeparator()
        m.act(e, "Copiar", self.copy_selected, "Ctrl+C", "copy")
        m.act(e, "Colar", self.paste, "Ctrl+V")
        m.act(e, "Duplicar", self.duplicate_selected, "Ctrl+D")
        m.act(e, "Selecionar tudo", self.select_all, "Ctrl+A")
        m.act(e, "Excluir", self.delete_selected, None, "trash")
        ins = menubar.addMenu("&Inserir")
        for tid, n, key in (("note", "Nota adesiva", "N"), ("text", "Texto", "T"), ("connector", "Conector", "L"),
                            ("pen", "Caneta", "P"), ("highlighter", "Marca-texto", None), ("select", "Selecionar", "V"),
                            ("hand", "Mão", "H")):
            m.act(ins, n, lambda _=False, t=tid: self.set_tool(t), key)
        sm = ins.addMenu("Forma")
        for k, n in SHAPES:
            m.act(sm, n, lambda _=False, k=k: self._pick_shape(k))
        v = menubar.addMenu("E&xibir")
        m.act(v, "Mostrar tudo", self.fit_all, "Ctrl+0", "fit")
        m.act(v, "Aumentar zoom", lambda: self.zoom(1.25), "Ctrl++", "plus")
        m.act(v, "Diminuir zoom", lambda: self.zoom(1 / 1.25), "Ctrl+-", "minus")
        a = m.act(v, "Grade de pontos", self._toggle_grid, None, "grid")
        a.setCheckable(True)
        a.setChecked(self.scene.grid)
        m.view_menu_common(v)

    def _toggle_grid(self):
        self.scene.grid = not self.scene.grid
        self.scene.update()
