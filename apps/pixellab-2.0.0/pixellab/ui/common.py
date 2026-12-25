"""Componentes compartilhados: visualizador, painel de ajustes, curvas, tarefas em segundo plano."""
import copy
import traceback

import numpy as np
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QPointF, QRectF, QTimer, QSize, QObject
from PyQt5.QtGui import QPainter, QPixmap, QColor, QPen, QPainterPath, QBrush, QImage
from PyQt5.QtWidgets import (QWidget, QLabel, QSlider, QHBoxLayout, QVBoxLayout, QToolButton,
                             QScrollArea, QFrame, QPushButton, QListWidget, QListWidgetItem,
                             QComboBox, QGridLayout, QSizePolicy, QApplication, QMessageBox,
                             QInputDialog, QTabWidget)

from ..core import adjustments as A
from ..core import presets as P
from ..core.imaging import np_to_qimage
from . import theme, accel
from .widgets import ResponsiveTabs


def np_to_pixmap(arr):
    return QPixmap.fromImage(np_to_qimage(arr))


def checker_brush(size=10):
    pm = QPixmap(size * 2, size * 2)
    c = theme.colors()
    dark = theme._current["name"] == "dark"
    pm.fill(QColor("#3a3a42" if dark else "#ffffff"))
    p = QPainter(pm)
    col = QColor("#2c2c33" if dark else "#e3e3e8")
    p.fillRect(0, 0, size, size, col)
    p.fillRect(size, size, size, size, col)
    p.end()
    return QBrush(pm)


# ------------------------------------------------------------ tarefas
class Worker(QThread):
    done = pyqtSignal(object)
    failed = pyqtSignal(str)
    progress = pyqtSignal(int, int, str)

    def __init__(self, fn, *args, **kw):
        super().__init__()
        self.fn, self.args, self.kw = fn, args, kw
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def cancelled(self):
        return self._cancel

    def run(self):
        try:
            self.done.emit(self.fn(*self.args, **self.kw))
        except Exception as e:
            traceback.print_exc()
            self.failed.emit(str(e))


_running = set()


def run_async(parent, fn, on_done, *args, status=None, on_fail=None, **kw):
    """Executa fn em segundo plano e chama on_done(resultado) na interface."""
    w = Worker(fn, *args, **kw)
    _running.add(w)
    win = parent.window() if parent is not None else None
    if status and win is not None and hasattr(win, "busy"):
        win.busy(status)

    def fin(res):
        _running.discard(w)
        if win is not None and hasattr(win, "idle"):
            win.idle()
        on_done(res)

    def fail(msg):
        _running.discard(w)
        if win is not None and hasattr(win, "idle"):
            win.idle()
        if on_fail:
            on_fail(msg)
        else:
            QMessageBox.warning(parent, "PixelLab", "Não foi possível concluir:\n" + msg)
    w.done.connect(fin)
    w.failed.connect(fail)
    w.start()
    return w


# ------------------------------------------------------------ visualizador
class ImageView(accel.surface_base()):
    """Mostra uma imagem com zoom/arrasto, comparação antes/depois e recorte."""
    cropChanged = pyqtSignal(object)
    clicked = pyqtSignal(float, float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(200, 150)
        self.setMouseTracking(True)
        self.pix = None
        self.before = None
        self.compare = False
        self.split = 0.5
        self.zoom = None  # None = ajustar à janela
        self.offset = QPointF(0, 0)
        self._drag = None
        self.crop_mode = False
        self.crop = [0, 0, 1, 1]
        self.crop_aspect = None
        self._crop_handle = None
        self.placeholder = "Abra uma foto para começar"

    def set_image(self, arr_or_pix, keep_view=True):
        self.pix = arr_or_pix if isinstance(arr_or_pix, QPixmap) else (np_to_pixmap(arr_or_pix) if arr_or_pix is not None else None)
        if not keep_view:
            self.zoom = None
            self.offset = QPointF(0, 0)
        self.update()

    def set_before(self, arr):
        self.before = np_to_pixmap(arr) if arr is not None else None
        self.update()

    def fit(self):
        self.zoom = None
        self.offset = QPointF(0, 0)
        self.update()

    def actual(self):
        self.zoom = 1.0
        self.offset = QPointF(0, 0)
        self.update()

    def _scale(self):
        if not self.pix:
            return 1
        if self.zoom is None:
            m = 24
            return min((self.width() - m) / max(1, self.pix.width()), (self.height() - m) / max(1, self.pix.height()), 4.0)
        return self.zoom

    def image_rect(self):
        if not self.pix:
            return QRectF()
        s = self._scale()
        w, h = self.pix.width() * s, self.pix.height() * s
        return QRectF((self.width() - w) / 2 + self.offset.x(), (self.height() - h) / 2 + self.offset.y(), w, h)

    def render(self):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(theme.colors()["canvas"]))
        if not self.pix:
            p.setPen(QColor(theme.colors()["muted"]))
            p.drawText(self.rect(), Qt.AlignCenter, self.placeholder)
            return
        r = self.image_rect()
        p.setRenderHint(QPainter.SmoothPixmapTransform, self._scale() < 2)
        p.fillRect(r, checker_brush())
        p.drawPixmap(r, self.pix, QRectF(self.pix.rect()))
        if self.compare and self.before is not None:
            sx = r.left() + r.width() * self.split
            p.save()
            p.setClipRect(QRectF(r.left(), r.top(), sx - r.left(), r.height()))
            p.drawPixmap(r, self.before, QRectF(self.before.rect()))
            p.restore()
            p.setPen(QPen(QColor("white"), 2))
            p.drawLine(QPointF(sx, r.top()), QPointF(sx, r.bottom()))
            p.setBrush(QColor("white"))
            p.drawEllipse(QPointF(sx, r.center().y()), 9, 9)
            self._label(p, QPointF(r.left() + 10, r.top() + 10), "Antes")
            self._label(p, QPointF(r.right() - 60, r.top() + 10), "Depois")
        if self.crop_mode:
            x0, y0, x1, y1 = self.crop
            cr = QRectF(r.left() + x0 * r.width(), r.top() + y0 * r.height(),
                        (x1 - x0) * r.width(), (y1 - y0) * r.height())
            path = QPainterPath()
            path.addRect(r)
            path.addRect(cr)
            p.fillPath(path, QColor(0, 0, 0, 150))
            p.setPen(QPen(QColor("white"), 1.5))
            p.setBrush(Qt.NoBrush)
            p.drawRect(cr)
            p.setPen(QPen(QColor(255, 255, 255, 110), 1))
            for i in (1, 2):
                p.drawLine(QPointF(cr.left() + cr.width() * i / 3, cr.top()), QPointF(cr.left() + cr.width() * i / 3, cr.bottom()))
                p.drawLine(QPointF(cr.left(), cr.top() + cr.height() * i / 3), QPointF(cr.right(), cr.top() + cr.height() * i / 3))
            p.setPen(QPen(QColor("white"), 4))
            for pt in (cr.topLeft(), cr.topRight(), cr.bottomLeft(), cr.bottomRight()):
                p.drawPoint(pt)

    def _label(self, p, pt, text):
        p.save()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 140))
        p.drawRoundedRect(QRectF(pt.x(), pt.y(), 54, 20), 6, 6)
        p.setPen(QColor("white"))
        p.drawText(QRectF(pt.x(), pt.y(), 54, 20), Qt.AlignCenter, text)
        p.restore()

    def to_image(self, pos):
        r = self.image_rect()
        if r.width() <= 0:
            return 0, 0
        return (pos.x() - r.left()) / r.width(), (pos.y() - r.top()) / r.height()

    def wheelEvent(self, e):
        if not self.pix:
            return
        old = self._scale()
        f = 1.15 if e.angleDelta().y() > 0 else 1 / 1.15
        new = max(0.05, min(16.0, old * f))
        # mantém o ponto sob o cursor fixo
        r = self.image_rect()
        pos = QPointF(e.pos())
        rel = (pos - r.topLeft()) / old
        self.zoom = new
        nr = self.image_rect()
        self.offset += pos - (nr.topLeft() + rel * new)
        self.update()

    def mousePressEvent(self, e):
        if not self.pix:
            return
        r = self.image_rect()
        if self.crop_mode and e.button() == Qt.LeftButton:
            u, v = self.to_image(e.pos())
            x0, y0, x1, y1 = self.crop
            tol = 14.0 / max(r.width(), 1), 14.0 / max(r.height(), 1)
            h = ""
            if abs(v - y0) < tol[1]:
                h += "t"
            elif abs(v - y1) < tol[1]:
                h += "b"
            if abs(u - x0) < tol[0]:
                h += "l"
            elif abs(u - x1) < tol[0]:
                h += "r"
            if not h and x0 < u < x1 and y0 < v < y1:
                h = "move"
            self._crop_handle = (h, u, v, list(self.crop)) if h else None
            if h:
                return
        if self.compare and e.button() == Qt.LeftButton:
            self.split = min(1, max(0, (e.pos().x() - r.left()) / max(1, r.width())))
            self._drag = ("split",)
            self.update()
            return
        if e.button() == Qt.LeftButton:
            u, v = self.to_image(e.pos())
            if 0 <= u <= 1 and 0 <= v <= 1:
                self.clicked.emit(u, v)
        self._drag = ("pan", QPointF(e.pos()), QPointF(self.offset))

    def mouseMoveEvent(self, e):
        if self._crop_handle:
            h, u0, v0, c0 = self._crop_handle
            u, v = self.to_image(e.pos())
            du, dv = u - u0, v - v0
            x0, y0, x1, y1 = c0
            if h == "move":
                w, hh = x1 - x0, y1 - y0
                x0 = min(max(0, x0 + du), 1 - w)
                y0 = min(max(0, y0 + dv), 1 - hh)
                x1, y1 = x0 + w, y0 + hh
            else:
                if "l" in h:
                    x0 = min(max(0, x0 + du), x1 - 0.05)
                if "r" in h:
                    x1 = max(min(1, x1 + du), x0 + 0.05)
                if "t" in h:
                    y0 = min(max(0, y0 + dv), y1 - 0.05)
                if "b" in h:
                    y1 = max(min(1, y1 + dv), y0 + 0.05)
                if self.crop_aspect and self.pix:
                    ar = self.crop_aspect * self.pix.height() / float(self.pix.width())
                    w = x1 - x0
                    nh = w / ar
                    if "t" in h:
                        y0 = max(0, y1 - nh)
                    else:
                        y1 = min(1, y0 + nh)
            self.crop = [x0, y0, x1, y1]
            self.cropChanged.emit(self.crop)
            self.update()
            return
        if not self._drag:
            return
        if self._drag[0] == "split":
            r = self.image_rect()
            self.split = min(1, max(0, (e.pos().x() - r.left()) / max(1, r.width())))
        elif self._drag[0] == "pan" and self.zoom is not None:
            self.offset = self._drag[2] + (QPointF(e.pos()) - self._drag[1])
        elif self._drag[0] == "pan":
            # começou a arrastar no modo "ajustar": muda para zoom fixo
            self.zoom = self._scale()
        self.update()

    def mouseReleaseEvent(self, e):
        self._drag = None
        self._crop_handle = None

    def mouseDoubleClickEvent(self, e):
        if self.zoom is None:
            self.actual()
        else:
            self.fit()


accel.install_render(ImageView)


# ------------------------------------------------------------ controles
class SliderRow(QWidget):
    valueChanged = pyqtSignal(str, float)

    def __init__(self, key, label, lo, hi, default, parent=None):
        super().__init__(parent)
        self.key, self.lo, self.hi, self.default = key, lo, hi, default
        self.steps = 1000 if isinstance(lo, float) or isinstance(hi, float) else int(hi - lo)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 2, 0, 2)
        lay.setSpacing(0)
        top = QHBoxLayout()
        self.lab = QLabel(label)
        self.val = QLabel()
        self.val.setObjectName("Muted")
        top.addWidget(self.lab)
        top.addStretch(1)
        top.addWidget(self.val)
        lay.addLayout(top)
        self.s = QSlider(Qt.Horizontal)
        self.s.setRange(0, self.steps)
        self.s.valueChanged.connect(self._changed)
        lay.addWidget(self.s)
        self.setToolTip("Clique duas vezes para voltar ao padrão")
        self._block = False
        self.set_value(default)

    def _to_slider(self, v):
        return int(round((v - self.lo) / float(self.hi - self.lo) * self.steps))

    def value(self):
        v = self.lo + self.s.value() / float(self.steps) * (self.hi - self.lo)
        return round(v, 2) if self.steps == 1000 else int(round(v))

    def set_value(self, v):
        self._block = True
        self.s.setValue(self._to_slider(v))
        self._block = False
        self._show()

    def _show(self):
        v = self.value()
        self.val.setText(("%+.2f" % v if self.lo < 0 else "%.2f" % v) if self.steps == 1000 else ("%+d" % v if self.lo < 0 else "%d" % v))
        self.lab.setStyleSheet("" if v == self.default else "color: %s;" % theme.ACCENT)

    def _changed(self):
        self._show()
        if not self._block:
            self.valueChanged.emit(self.key, self.value())

    def mouseDoubleClickEvent(self, e):
        self.set_value(self.default)
        self.valueChanged.emit(self.key, self.default)


class CurveWidget(QWidget):
    changed = pyqtSignal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(170)
        self.points = [[0.0, 0.0], [1.0, 1.0]]
        self.hist = None
        self._drag = None
        self.setToolTip("Clique para adicionar pontos, arraste para ajustar, clique com o botão direito para remover")

    def set_points(self, pts):
        self.points = [list(p) for p in pts]
        self.update()

    def _r(self):
        return QRectF(8, 8, self.width() - 16, self.height() - 16)

    def _to(self, p):
        r = self._r()
        return QPointF(r.left() + p[0] * r.width(), r.bottom() - p[1] * r.height())

    def _from(self, pos):
        r = self._r()
        return [min(1, max(0, (pos.x() - r.left()) / r.width())), min(1, max(0, (r.bottom() - pos.y()) / r.height()))]

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self._r()
        c = theme.colors()
        p.fillRect(r, QColor(c["panel2"]))
        if self.hist is not None:
            h = np.asarray(self.hist, float)
            h = h / max(h.max(), 1)
            path = QPainterPath()
            path.moveTo(r.left(), r.bottom())
            for i, v in enumerate(h):
                path.lineTo(r.left() + i / (len(h) - 1) * r.width(), r.bottom() - v * r.height() * 0.9)
            path.lineTo(r.right(), r.bottom())
            p.fillPath(path, QColor(150, 150, 170, 60))
        p.setPen(QPen(QColor(c["border"]), 1))
        for i in (1, 2, 3):
            p.drawLine(QPointF(r.left() + r.width() * i / 4, r.top()), QPointF(r.left() + r.width() * i / 4, r.bottom()))
            p.drawLine(QPointF(r.left(), r.top() + r.height() * i / 4), QPointF(r.right(), r.top() + r.height() * i / 4))
        p.drawLine(self._to((0, 0)), self._to((1, 1)))
        lut = A._curve_lut(self.points, 128)
        path = QPainterPath()
        for i, v in enumerate(lut):
            pt = self._to((i / 127.0, float(v)))
            path.moveTo(pt) if i == 0 else path.lineTo(pt)
        p.setPen(QPen(QColor(theme.ACCENT), 2))
        p.drawPath(path)
        p.setBrush(QColor("white"))
        p.setPen(QPen(QColor(theme.ACCENT), 2))
        for pt in self.points:
            p.drawEllipse(self._to(pt), 5, 5)

    def _nearest(self, pos):
        best, bd = None, 12
        for i, pt in enumerate(self.points):
            q = self._to(pt)
            d = ((q.x() - pos.x()) ** 2 + (q.y() - pos.y()) ** 2) ** 0.5
            if d < bd:
                best, bd = i, d
        return best

    def mousePressEvent(self, e):
        i = self._nearest(e.pos())
        if e.button() == Qt.RightButton:
            if i is not None and 0 < i < len(self.points) - 1:
                self.points.pop(i)
                self.changed.emit(self.points)
                self.update()
            return
        if i is None:
            self.points.append(self._from(e.pos()))
            self.points.sort()
            i = self._nearest(e.pos())
        self._drag = i
        self.update()

    def mouseMoveEvent(self, e):
        if self._drag is None:
            return
        v = self._from(e.pos())
        i = self._drag
        if i == 0:
            v[0] = 0.0
        elif i == len(self.points) - 1:
            v[0] = 1.0
        else:
            v[0] = min(max(v[0], self.points[i - 1][0] + 0.01), self.points[i + 1][0] - 0.01)
        self.points[i] = v
        self.update()
        self.changed.emit(self.points)

    def mouseReleaseEvent(self, e):
        self._drag = None

    def mouseDoubleClickEvent(self, e):
        self.points = [[0.0, 0.0], [1.0, 1.0]]
        self.update()
        self.changed.emit(self.points)


class Histogram(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(70)
        self.data = None

    def set_data(self, hist):
        self.data = hist
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.colors()["panel2"]))
        p.drawRoundedRect(r, 6, 6)
        if not self.data:
            return
        m = max(max(h.max() for h in self.data[:3]), 1)
        p.setCompositionMode(QPainter.CompositionMode_Plus)
        for h, col in zip(self.data[:3], ((220, 60, 60), (60, 200, 80), (60, 110, 230))):
            path = QPainterPath()
            path.moveTo(r.left(), r.bottom())
            for i, v in enumerate(h):
                path.lineTo(r.left() + i / (len(h) - 1) * r.width(), r.bottom() - (v / m) ** 0.7 * r.height())
            path.lineTo(r.right(), r.bottom())
            p.fillPath(path, QColor(col[0], col[1], col[2], 120))


class Collapsible(QWidget):
    def __init__(self, title, content, open_=True, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 4)
        lay.setSpacing(2)
        self.btn = QToolButton()
        self.btn.setText(title.upper())
        self.btn.setCheckable(True)
        self.btn.setChecked(open_)
        self.btn.setStyleSheet("QToolButton { font-weight: bold; font-size: 8pt; border: none; color: %s; }"
                               "QToolButton:checked { background: transparent; color: %s; }" % (theme.colors()["muted"], theme.colors()["text"]))
        self.btn.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.btn.setArrowType(Qt.DownArrow if open_ else Qt.RightArrow)
        self.btn.toggled.connect(self._toggle)
        lay.addWidget(self.btn)
        self.content = content
        lay.addWidget(content)
        content.setVisible(open_)

    def _toggle(self, on):
        self.btn.setArrowType(Qt.DownArrow if on else Qt.RightArrow)
        self.content.setVisible(on)


class AdjustmentPanel(QWidget):
    """Painel completo de ajustes. Emite 'changed' com o dicionário de parâmetros."""
    changed = pyqtSignal(dict)
    autoRequested = pyqtSignal()

    _clipboard = None

    def __init__(self, parent=None, show_presets=True, show_geometry=False):
        super().__init__(parent)
        self.params = A.default_params()
        self.rows = {}
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        top = QHBoxLayout()
        self.auto_btn = QPushButton("  Aprimorar")
        self.auto_btn.setIcon(theme.icon("magic", 18, "white"))
        self.auto_btn.setObjectName("Magic")
        self.auto_btn.setToolTip("Analisa a imagem e ajusta luz, cor e detalhe automaticamente")
        self.auto_btn.clicked.connect(self.autoRequested)
        reset = QPushButton("Redefinir")
        reset.clicked.connect(self.reset)
        top.addWidget(self.auto_btn, 1)
        top.addWidget(reset)
        outer.addLayout(top)

        self.histogram = Histogram()
        outer.addWidget(self.histogram)

        tabs = ResponsiveTabs()
        outer.addWidget(tabs, 1)

        # --- aba Ajustes
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        il = QVBoxLayout(inner)
        il.setContentsMargins(4, 0, 8, 0)
        for sec in A.SECTIONS:
            box = QWidget()
            bl = QVBoxLayout(box)
            bl.setContentsMargins(0, 0, 0, 0)
            for (k, lab, lo, hi, d, s) in A.SLIDERS:
                if s != sec:
                    continue
                row = SliderRow(k, lab, lo, hi, d)
                row.valueChanged.connect(self._slider)
                self.rows[k] = row
                bl.addWidget(row)
            il.addWidget(Collapsible(sec, box, sec in ("Luz", "Cor")))
        il.addStretch(1)
        scroll.setWidget(inner)
        tabs.addTab(scroll, theme.icon("settings", 16), "Ajustes")

        # --- aba Curvas
        cw = QWidget()
        cl = QVBoxLayout(cw)
        cl.addWidget(QLabel("Curva de tons (RGB)"))
        self.curve = CurveWidget()
        self.curve.changed.connect(self._curve)
        cl.addWidget(self.curve)
        hint = QLabel("Clique para criar pontos. Botão direito remove. Duplo clique redefine.")
        hint.setWordWrap(True)
        hint.setObjectName("Muted")
        cl.addWidget(hint)
        presets_row = QHBoxLayout()
        for name, pts in (("Linear", [[0, 0], [1, 1]]), ("Contraste S", [[0, 0], [0.25, 0.18], [0.75, 0.82], [1, 1]]),
                          ("Clarear", [[0, 0], [0.5, 0.62], [1, 1]]), ("Fosco", [[0, 0.1], [0.5, 0.5], [1, 0.92]])):
            b = QPushButton(name)
            b.clicked.connect(lambda _=False, p=pts: (self.curve.set_points(p), self._curve(p)))
            presets_row.addWidget(b)
        cl.addLayout(presets_row)
        cl.addStretch(1)
        tabs.addTab(cw, theme.icon("line", 16), "Curvas")

        # --- aba Cor seletiva (HSL)
        hw = QScrollArea()
        hw.setWidgetResizable(True)
        hin = QWidget()
        hl = QVBoxLayout(hin)
        self.hsl_combo = QComboBox()
        for key, lab, hue in A.HSL_COLORS:
            self.hsl_combo.addItem(lab, key)
        self.hsl_combo.currentIndexChanged.connect(self._hsl_sel)
        hl.addWidget(QLabel("Cor a ajustar"))
        hl.addWidget(self.hsl_combo)
        self.hsl_rows = [SliderRow("h", "Matiz", -60, 60, 0), SliderRow("s", "Saturação", -100, 100, 0),
                         SliderRow("l", "Luminância", -100, 100, 0)]
        for i, r in enumerate(self.hsl_rows):
            r.valueChanged.connect(lambda _k, v, i=i: self._hsl(i, v))
            hl.addWidget(r)
        hl.addStretch(1)
        hw.setWidget(hin)
        tabs.addTab(hw, theme.icon("palette", 16), "Cor seletiva")

        # --- aba Predefinições
        if show_presets:
            pw = QWidget()
            pl = QVBoxLayout(pw)
            self.preset_list = QListWidget()
            self.preset_list.itemClicked.connect(self._preset)
            pl.addWidget(self.preset_list, 1)
            self.strength = SliderRow("strength", "Intensidade", 0, 100, 100)
            self.strength.valueChanged.connect(lambda *_: self._preset(self.preset_list.currentItem()))
            pl.addWidget(self.strength)
            row = QHBoxLayout()
            sv = QPushButton("Salvar atual…")
            sv.clicked.connect(self._save_preset)
            dl = QPushButton("Excluir")
            dl.clicked.connect(self._del_preset)
            row.addWidget(sv)
            row.addWidget(dl)
            pl.addLayout(row)
            tabs.addTab(pw, theme.icon("star", 16), "Looks")
            self.refresh_presets()

        cp = QHBoxLayout()
        b1 = QPushButton("Copiar ajustes")
        b1.clicked.connect(self.copy_params)
        b2 = QPushButton("Colar ajustes")
        b2.clicked.connect(self.paste_params)
        cp.addWidget(b1)
        cp.addWidget(b2)
        outer.addLayout(cp)

    # ------------------------------------------------------------------
    def refresh_presets(self):
        self.preset_list.clear()
        for name in P.all_presets():
            it = QListWidgetItem(name)
            if name not in P.BUILTIN:
                it.setText(name + "  (meu)")
                it.setData(Qt.UserRole, name)
            else:
                it.setData(Qt.UserRole, name)
            self.preset_list.addItem(it)

    def _preset(self, item):
        if item is None:
            return
        name = item.data(Qt.UserRole)
        p = P.preset_params(name, self.strength.value() / 100.0)
        for k in ("rotate", "rot90", "flip_h", "flip_v", "crop"):
            p[k] = self.params.get(k, p[k])
        self.set_params(p, emit=True)

    def _save_preset(self):
        name, ok = QInputDialog.getText(self, "Salvar look", "Nome do look:")
        if ok and name.strip():
            P.save_user_preset(name.strip(), self.params)
            self.refresh_presets()

    def _del_preset(self):
        it = self.preset_list.currentItem()
        if it and it.data(Qt.UserRole) not in P.BUILTIN:
            P.delete_user_preset(it.data(Qt.UserRole))
            self.refresh_presets()

    def _slider(self, key, v):
        self.params[key] = v
        self.changed.emit(copy.deepcopy(self.params))

    def _curve(self, pts):
        self.params["curve"] = [list(p) for p in pts]
        self.changed.emit(copy.deepcopy(self.params))

    def _hsl_sel(self):
        key = self.hsl_combo.currentData()
        vals = self.params["hsl"].get(key, [0, 0, 0])
        for r, v in zip(self.hsl_rows, vals):
            r.set_value(v)

    def _hsl(self, i, v):
        key = self.hsl_combo.currentData()
        vals = list(self.params["hsl"].get(key, [0, 0, 0]))
        vals[i] = v
        self.params["hsl"][key] = vals
        self.changed.emit(copy.deepcopy(self.params))

    def set_params(self, params, emit=False):
        self.params = A.normalize(params)
        for k, row in self.rows.items():
            row.set_value(self.params[k])
        self.curve.set_points(self.params["curve"])
        self._hsl_sel()
        if emit:
            self.changed.emit(copy.deepcopy(self.params))

    def reset(self):
        keep = {k: self.params[k] for k in ("rotate", "rot90", "flip_h", "flip_v", "crop")}
        p = A.default_params()
        p.update(keep)
        self.set_params(p, emit=True)

    def copy_params(self):
        AdjustmentPanel._clipboard = copy.deepcopy(self.params)
        win = self.window()
        if hasattr(win, "toast"):
            win.toast("Ajustes copiados")

    def paste_params(self):
        if AdjustmentPanel._clipboard:
            p = copy.deepcopy(AdjustmentPanel._clipboard)
            for k in ("rotate", "rot90", "flip_h", "flip_v", "crop"):
                p[k] = self.params.get(k)
            self.set_params(p, emit=True)


def section_label(text):
    l = QLabel(text.upper())
    l.setObjectName("Section")
    return l


def tool_button(icon_name, tip, checkable=False, size=22, text=None):
    b = QToolButton()
    b.setIcon(theme.icon(icon_name, size))
    b.setIconSize(QSize(size, size))
    b.setToolTip(tip)
    b.setCheckable(checkable)
    if text:
        b.setText(text)
        b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
    return b
