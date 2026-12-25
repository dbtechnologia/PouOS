"""Componentes de layout responsivo: divisórias arrastáveis com memória,
barras que quebram linha, abas que viram ícones e caixa de ferramentas adaptável."""
from PyQt5.QtCore import Qt, QRect, QSize, QPoint, QSettings, pyqtSignal
from PyQt5.QtWidgets import (QLayout, QSizePolicy, QSplitter, QTabWidget, QWidget, QGridLayout,
                             QToolButton, QScrollArea, QFrame, QVBoxLayout, QSplitterHandle)
from PyQt5.QtGui import QPainter, QColor

from . import theme


class FlowLayout(QLayout):
    """Layout que distribui os itens em linhas e quebra quando falta espaço."""

    def __init__(self, parent=None, margin=6, hspacing=6, vspacing=4):
        super().__init__(parent)
        self.setContentsMargins(margin, margin // 2, margin, margin // 2)
        self._items = []
        self._h = hspacing
        self._v = vspacing

    def addItem(self, item):
        self._items.append(item)

    def addStretch(self, *_a):
        pass   # compatível com QHBoxLayout: o fluxo já alinha à esquerda

    def addSpacing(self, w):
        sp = QWidget()
        sp.setFixedWidth(int(w))
        self.addWidget(sp)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientations(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return self._do(QRect(0, 0, w, 0), True)

    def setGeometry(self, r):
        super().setGeometry(r)
        self._do(r, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        s = QSize()
        for it in self._items:
            s = s.expandedTo(it.minimumSize())
        m = self.contentsMargins()
        return s + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _do(self, rect, test):
        m = self.contentsMargins()
        r = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x, y, line_h = r.x(), r.y(), 0
        for it in self._items:
            w = it.widget()
            if w is not None and w.isHidden():
                continue
            sh = it.sizeHint()
            nx = x + sh.width() + self._h
            if nx - self._h > r.right() and line_h > 0:
                x = r.x()
                y += line_h + self._v
                nx = x + sh.width() + self._h
                line_h = 0
            if not test:
                it.setGeometry(QRect(QPoint(x, y), sh))
            x = nx
            line_h = max(line_h, sh.height())
        return y + line_h - rect.y() + m.bottom()


class FlowBar(QFrame):
    """Barra de ferramentas que quebra em várias linhas em janelas estreitas."""

    def __init__(self, object_name="TopBar"):
        super().__init__()
        self.setObjectName(object_name)
        self.flow = FlowLayout(self, 8, 6, 4)
        sp = QSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
        sp.setHeightForWidth(True)
        self.setSizePolicy(sp)

    def heightForWidth(self, w):
        return self.flow.heightForWidth(w)

    def hasHeightForWidth(self):
        return True

    def sizeHint(self):
        w = self.width() if self.width() > 50 else 800
        return QSize(w, self.flow.heightForWidth(w))

    def minimumSizeHint(self):
        return QSize(60, self.flow.heightForWidth(max(self.width(), 60)))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        h = self.flow.heightForWidth(self.width())
        if self.minimumHeight() != h:
            self.setMinimumHeight(h)
            self.setMaximumHeight(h)

    def clear(self):
        while self.flow.count():
            it = self.flow.takeAt(0)
            if it.widget():
                it.widget().deleteLater()


class Handle(QSplitterHandle):
    def __init__(self, o, parent):
        super().__init__(o, parent)
        self.setMouseTracking(True)
        self._hover = False

    def enterEvent(self, e):
        self._hover = True
        self.update()

    def leaveEvent(self, e):
        self._hover = False
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        c = QColor(theme.ACCENT) if self._hover else QColor(theme.colors()["border"])
        r = self.rect()
        if self.orientation() == Qt.Horizontal:
            p.fillRect(r.center().x() - (1 if self._hover else 0), r.top(), 2 if self._hover else 1, r.height(), c)
            if self._hover:
                for dy in (-8, 0, 8):
                    p.fillRect(r.center().x() - 2, r.center().y() + dy - 1, 5, 3, c)
        else:
            p.fillRect(r.left(), r.center().y(), r.width(), 2 if self._hover else 1, c)


class Splitter(QSplitter):
    """Divisória arrastável que lembra o tamanho de cada painel entre sessões.
    Duplo clique na divisória recolhe/expande o painel lateral."""

    def __init__(self, key, orientation=Qt.Horizontal):
        super().__init__(orientation)
        self.key = "layout/" + key
        self.setHandleWidth(7)
        self.setChildrenCollapsible(True)
        self.splitterMoved.connect(lambda *_: self.save())
        self._saved = None

    def createHandle(self):
        h = Handle(self.orientation(), self)
        h.mouseDoubleClickEvent = lambda e, h=h: self._toggle(h)
        return h

    def _toggle(self, handle):
        i = self.indexOf(handle)
        sizes = self.sizes()
        a, b = i - 1, i
        if a < 0 or b >= len(sizes):
            return
        side = a if sizes[a] <= sizes[b] else b          # o painel menor é o lateral
        other = b if side == a else a
        if sizes[side] > 0:
            self._last = sizes[side]
            sizes[other] += sizes[side]
            sizes[side] = 0
        else:
            restore = getattr(self, "_last", 280)
            sizes[side] = restore
            sizes[other] = max(100, sizes[other] - restore)
        self.setSizes(sizes)
        self.save()

    def restore(self, default_sizes):
        st = QSettings("PixelLab", "PixelLab").value(self.key)
        if st is not None:
            try:
                if self.restoreState(st):
                    return
            except TypeError:
                pass
        self.setSizes(default_sizes)

    def save(self):
        QSettings("PixelLab", "PixelLab").setValue(self.key, self.saveState())


class ResponsiveTabs(QTabWidget):
    """Abas que mostram o texto inteiro e, se faltar espaço, viram só ícones (com dica)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._labels = []
        self.tabBar().setElideMode(Qt.ElideNone)
        self.tabBar().setExpanding(False)
        self.setUsesScrollButtons(True)
        self.setDocumentMode(True)

    def addTab(self, w, *args):
        idx = super().addTab(w, *args)
        text = args[-1] if args else ""
        self._labels.append(text)
        self.setTabToolTip(idx, text)
        self._fit()
        return idx

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit()

    def _fit(self):
        """Ícone + texto → só texto → só ícone, conforme a largura disponível."""
        if not self._labels:
            return
        if not hasattr(self, "_icons"):
            self._icons = [self.tabIcon(i) for i in range(self.count())]
        while len(self._icons) < self.count():
            self._icons.append(self.tabIcon(len(self._icons)))
        fm = self.tabBar().fontMetrics()
        adv = getattr(fm, "horizontalAdvance", None) or fm.width   # Qt < 5.11
        has_icons = all(not ic.isNull() for ic in self._icons)
        avail = self.width() - 6
        full = sum(adv(t) + 46 for t in self._labels)
        text_only = sum(adv(t) + 22 for t in self._labels)
        from PyQt5.QtGui import QIcon
        for i, t in enumerate(self._labels):
            if full <= avail or not has_icons:
                self.setTabText(i, t)
                self.setTabIcon(i, self._icons[i])
            elif text_only <= avail:
                self.setTabText(i, t)
                self.setTabIcon(i, QIcon())
            else:
                self.setTabText(i, "")
                self.setTabIcon(i, self._icons[i])


class ToolGrid(QWidget):
    """Caixa de ferramentas que reorganiza as colunas conforme a largura."""

    def __init__(self, cell=38):
        super().__init__()
        self.setObjectName("ToolBox")
        self.cell = cell
        self.buttons = []
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(2)
        self.grid.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        self._cols = 0

    def add(self, b):
        self.buttons.append(b)
        self._relayout(force=True)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._relayout()

    def _relayout(self, force=False):
        cols = max(1, (self.width() + 2) // (self.cell + 2))
        if cols == self._cols and not force:
            return
        self._cols = cols
        for b in self.buttons:
            self.grid.removeWidget(b)
        for i, b in enumerate(self.buttons):
            self.grid.addWidget(b, i // cols, i % cols)

    def minimumSizeHint(self):
        rows = (len(self.buttons) + 1) // 2
        return QSize(self.cell + 4, min(rows, 4) * (self.cell + 2))

    def sizeHint(self):
        cols = max(1, self._cols or 2)
        rows = (len(self.buttons) + cols - 1) // cols
        return QSize(cols * (self.cell + 2), rows * (self.cell + 2))
