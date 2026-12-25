"""Tema visual (claro/escuro) e ícones desenhados em tempo real.

Os ícones são desenhados com QPainter, assim o aplicativo não depende de
nenhum tema de ícones instalado no sistema (útil no FreeBSD e em
instalações mínimas do Debian/Ubuntu).
"""
from PyQt5.QtCore import Qt, QPointF, QRectF
from PyQt5.QtGui import (QColor, QIcon, QPainter, QPainterPath, QPalette, QPen,
                         QPixmap, QFont, QLinearGradient, QPolygonF)
from PyQt5.QtWidgets import QApplication, QStyleFactory

ACCENT = "#7c5cff"
ACCENT2 = "#ff5c8a"

DARK = {
    "bg": "#1c1d22", "panel": "#25262d", "panel2": "#2e2f37", "border": "#3a3b45",
    "text": "#e9e9ef", "muted": "#9a9bab", "canvas": "#141518", "hover": "#343541",
}
LIGHT = {
    "bg": "#f3f3f6", "panel": "#ffffff", "panel2": "#ececf1", "border": "#d6d6de",
    "text": "#1d1d24", "muted": "#6b6b7b", "canvas": "#dcdce3", "hover": "#e4e4ec",
}

_current = {"name": "dark", "c": DARK}


def colors():
    return _current["c"]


def _close_icon_path(color):
    """Ícone de fechar das abas (desenhado aqui; não depende do tema do sistema)."""
    import os
    import tempfile
    d = os.path.join(tempfile.gettempdir(), "pixellab-%s" % os.getuid() if hasattr(os, "getuid") else "pixellab")
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, "close-%s.png" % color.strip("#"))
    if not os.path.exists(p):
        pm = QPixmap(32, 32)
        pm.fill(Qt.transparent)
        pa = QPainter(pm)
        pa.setRenderHint(QPainter.Antialiasing)
        pa.setPen(QPen(QColor(color), 3.2, Qt.SolidLine, Qt.RoundCap))
        pa.drawLine(QPointF(10, 10), QPointF(22, 22))
        pa.drawLine(QPointF(22, 10), QPointF(10, 22))
        pa.end()
        pm.save(p)
    return p


def apply_theme(app, name="dark"):
    c = DARK if name == "dark" else LIGHT
    _current["name"] = name
    _current["c"] = c
    app.setStyle(QStyleFactory.create("Fusion"))
    pal = QPalette()
    pal.setColor(QPalette.Window, QColor(c["bg"]))
    pal.setColor(QPalette.WindowText, QColor(c["text"]))
    pal.setColor(QPalette.Base, QColor(c["panel"]))
    pal.setColor(QPalette.AlternateBase, QColor(c["panel2"]))
    pal.setColor(QPalette.Text, QColor(c["text"]))
    pal.setColor(QPalette.Button, QColor(c["panel2"]))
    pal.setColor(QPalette.ButtonText, QColor(c["text"]))
    pal.setColor(QPalette.Highlight, QColor(ACCENT))
    pal.setColor(QPalette.HighlightedText, QColor("#ffffff"))
    pal.setColor(QPalette.ToolTipBase, QColor(c["panel2"]))
    pal.setColor(QPalette.ToolTipText, QColor(c["text"]))
    pal.setColor(QPalette.PlaceholderText, QColor(c["muted"]))
    pal.setColor(QPalette.Disabled, QPalette.Text, QColor(c["muted"]))
    pal.setColor(QPalette.Disabled, QPalette.ButtonText, QColor(c["muted"]))
    app.setPalette(pal)
    app.setStyleSheet(stylesheet(c) + """
    QTabBar::close-button { image: url(%s); subcontrol-position: right; width: 14px; height: 14px; }
    QTabBar::close-button:hover { background: %s; border-radius: 4px; }
    """ % (_close_icon_path(c["muted"]).replace("\\", "/"), c["hover"]))


def stylesheet(c):
    return """
    QWidget { font-size: 10pt; }
    QMainWindow, QDialog { background: %(bg)s; }
    QToolTip { border: 1px solid %(border)s; padding: 4px; }
    #ModeBar { background: %(panel)s; border-right: 1px solid %(border)s; }
    #ModeBar QToolButton { border: none; border-radius: 10px; padding: 6px; margin: 3px 6px;
        color: %(muted)s; font-size: 8pt; }
    #ModeBar QToolButton:hover { background: %(hover)s; color: %(text)s; }
    #ModeBar QToolButton:checked { background: %(acc)s; color: white; }
    #Panel, QDockWidget > QWidget { background: %(panel)s; }
    #Side { background: %(panel)s; border-left: 1px solid %(border)s; }
    #SideL { background: %(panel)s; border-right: 1px solid %(border)s; }
    #TopBar { background: %(panel)s; border-bottom: 1px solid %(border)s; }
    #ToolBox QToolButton { border: none; border-radius: 8px; padding: 5px; margin: 1px; }
    #ToolBox QToolButton:hover { background: %(hover)s; }
    #ToolBox QToolButton:checked { background: %(acc)s; }
    QPushButton { background: %(panel2)s; border: 1px solid %(border)s; border-radius: 7px;
        padding: 5px 12px; }
    QPushButton:hover { background: %(hover)s; }
    QPushButton:pressed { background: %(border)s; }
    QPushButton#Primary { background: %(acc)s; color: white; border: none; font-weight: bold; }
    QPushButton#Primary:hover { background: #8d71ff; }
    QPushButton#Magic { color: white; border: none; font-weight: bold;
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 %(acc)s, stop:1 %(acc2)s); }
    QPushButton:checked { background: %(acc)s; color: white; border: none; }
    QToolButton { border-radius: 6px; padding: 4px; }
    QToolButton:hover { background: %(hover)s; }
    QToolButton:checked { background: %(acc)s; color: white; }
    QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QTextEdit, QPlainTextEdit {
        background: %(panel2)s; border: 1px solid %(border)s; border-radius: 6px; padding: 4px 6px; }
    QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus { border: 1px solid %(acc)s; }
    QComboBox QAbstractItemView { background: %(panel)s; selection-background-color: %(acc)s; }
    QSlider::groove:horizontal { height: 4px; background: %(border)s; border-radius: 2px; }
    QSlider::sub-page:horizontal { background: %(acc)s; border-radius: 2px; }
    QSlider::handle:horizontal { background: white; width: 14px; height: 14px; margin: -5px 0;
        border-radius: 7px; border: 1px solid %(border)s; }
    QListWidget, QTreeWidget { background: %(panel)s; border: none; outline: none; }
    QListWidget::item { border-radius: 6px; padding: 3px; }
    QListWidget::item:selected { background: %(acc)s; color: white; }
    QListWidget::item:hover { background: %(hover)s; }
    QScrollArea { border: none; background: transparent; }
    QScrollBar:vertical { width: 10px; background: transparent; }
    QScrollBar::handle:vertical { background: %(border)s; border-radius: 5px; min-height: 30px; }
    QScrollBar:horizontal { height: 10px; background: transparent; }
    QScrollBar::handle:horizontal { background: %(border)s; border-radius: 5px; min-width: 30px; }
    QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
    QMenuBar { background: %(panel)s; border-bottom: 1px solid %(border)s; }
    QMenuBar::item:selected { background: %(hover)s; border-radius: 4px; }
    QMenu { background: %(panel)s; border: 1px solid %(border)s; padding: 4px; }
    QMenu::item { padding: 5px 22px 5px 22px; border-radius: 4px; }
    QMenu::item:selected { background: %(acc)s; color: white; }
    QMenu::separator { height: 1px; background: %(border)s; margin: 4px 8px; }
    QTabWidget::pane { border: none; }
    QTabBar::tab { padding: 6px 12px; border: none; color: %(muted)s; }
    QTabBar::tab:selected { color: %(text)s; border-bottom: 2px solid %(acc)s; }
    QGroupBox { border: 1px solid %(border)s; border-radius: 8px; margin-top: 14px; padding-top: 6px; }
    QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; color: %(muted)s; }
    QStatusBar { background: %(panel)s; color: %(muted)s; border-top: 1px solid %(border)s; }
    QProgressBar { border: 1px solid %(border)s; border-radius: 6px; text-align: center; height: 14px; }
    QProgressBar::chunk { background: %(acc)s; border-radius: 5px; }
    QLabel#Title { font-size: 20pt; font-weight: bold; }
    QLabel#H2 { font-size: 12pt; font-weight: bold; }
    QLabel#Muted { color: %(muted)s; }
    QLabel#Section { color: %(muted)s; font-weight: bold; font-size: 8pt; letter-spacing: 1px; }
    QFrame#Card { background: %(panel)s; border: 1px solid %(border)s; border-radius: 14px; }
    QFrame#Card:hover { border: 1px solid %(acc)s; }
    QCheckBox::indicator { width: 16px; height: 16px; }
    """ % dict(c, acc=ACCENT, acc2=ACCENT2)


# ------------------------------------------------------------------ ícones
def icon(name, size=24, color=None):
    pm = QPixmap(size * 2, size * 2)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size * 2 / 24.0, size * 2 / 24.0)
    col = QColor(color or colors()["text"])
    pen = QPen(col, 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    _draw(p, name, col)
    p.end()
    return QIcon(pm)


def _poly(p, pts, close=True):
    poly = QPolygonF([QPointF(x, y) for x, y in pts])
    if close:
        p.drawPolygon(poly)
    else:
        p.drawPolyline(poly)


def _draw(p, n, col):
    R = QRectF
    if n == "home":
        _poly(p, [(4, 11), (12, 4), (20, 11)], False)
        p.drawRect(R(6.5, 11, 11, 9))
    elif n == "editor":
        p.drawRoundedRect(R(3, 4, 18, 14), 2, 2)
        _poly(p, [(5, 16), (10, 10), (13, 13), (15, 11), (19, 16)], False)
        p.drawEllipse(R(15, 6.5, 3, 3))
    elif n == "photos":
        p.drawRoundedRect(R(3, 6, 18, 13), 2, 2)
        p.drawEllipse(R(8.5, 8.5, 7, 7))
        p.drawLine(QPointF(8, 6), QPointF(10, 4))
        p.drawLine(QPointF(10, 4), QPointF(14, 4))
        p.drawLine(QPointF(14, 4), QPointF(16, 6))
    elif n == "board":
        p.drawRoundedRect(R(3, 3, 8, 8), 1.5, 1.5)
        p.drawEllipse(R(13, 13, 8, 8))
        p.drawLine(QPointF(11, 7), QPointF(17, 7))
        p.drawLine(QPointF(17, 7), QPointF(17, 13))
        _poly(p, [(4, 21), (7, 14), (10, 21)])
    elif n == "create":
        path = QPainterPath()
        path.moveTo(12, 3)
        path.quadTo(13, 11, 21, 12)
        path.quadTo(13, 13, 12, 21)
        path.quadTo(11, 13, 3, 12)
        path.quadTo(11, 11, 12, 3)
        p.drawPath(path)
        p.drawLine(QPointF(19, 3), QPointF(19, 7))
        p.drawLine(QPointF(17, 5), QPointF(21, 5))
    elif n == "move":
        for a, b, c, d in ((12, 3, 12, 21), (3, 12, 21, 12)):
            p.drawLine(QPointF(a, b), QPointF(c, d))
        _poly(p, [(9, 6), (12, 3), (15, 6)], False)
        _poly(p, [(9, 18), (12, 21), (15, 18)], False)
        _poly(p, [(6, 9), (3, 12), (6, 15)], False)
        _poly(p, [(18, 9), (21, 12), (18, 15)], False)
    elif n == "select":
        _poly(p, [(5, 3), (5, 19), (9, 15), (12, 21), (14.5, 20), (11.5, 14), (17, 14)])
    elif n == "brush":
        p.drawLine(QPointF(20, 4), QPointF(10, 14))
        path = QPainterPath()
        path.moveTo(10, 13)
        path.cubicTo(6, 13, 7, 18, 3, 20)
        path.cubicTo(8, 21, 12, 19, 11, 15)
        p.drawPath(path)
    elif n == "pencil":
        _poly(p, [(4, 20), (5, 15), (16, 4), (20, 8), (9, 19)])
        p.drawLine(QPointF(14, 6), QPointF(18, 10))
    elif n == "eraser":
        _poly(p, [(8, 20), (3, 15), (13, 5), (20, 12), (12, 20)])
        p.drawLine(QPointF(8, 10), QPointF(15, 17))
        p.drawLine(QPointF(12, 20), QPointF(21, 20))
    elif n == "fill":
        _poly(p, [(5, 11), (11, 5), (18, 12), (12, 18)])
        path = QPainterPath()
        path.moveTo(19, 15)
        path.quadTo(22, 19, 19, 20)
        path.quadTo(16, 19, 19, 15)
        p.drawPath(path)
    elif n == "picker":
        p.drawLine(QPointF(4, 20), QPointF(13, 11))
        p.drawEllipse(R(13, 4, 7, 7))
        p.drawLine(QPointF(11, 9), QPointF(15, 13))
    elif n == "rect_sel":
        pen = p.pen()
        pen.setStyle(Qt.DashLine)
        p.setPen(pen)
        p.drawRect(R(4, 5, 16, 14))
    elif n == "ellipse_sel":
        pen = p.pen()
        pen.setStyle(Qt.DashLine)
        p.setPen(pen)
        p.drawEllipse(R(3, 5, 18, 14))
    elif n == "wand":
        p.drawLine(QPointF(4, 20), QPointF(15, 9))
        for a, b, c, d in ((17, 3, 17, 7), (15, 5, 19, 5), (20, 9, 22, 9), (21, 8, 21, 10), (12, 4, 12, 6)):
            p.drawLine(QPointF(a, b), QPointF(c, d))
    elif n == "lasso":
        p.drawEllipse(R(4, 4, 16, 11))
        path = QPainterPath()
        path.moveTo(8, 14)
        path.cubicTo(6, 18, 10, 19, 9, 21)
        p.drawPath(path)
    elif n == "crop":
        _poly(p, [(7, 3), (7, 17), (21, 17)], False)
        _poly(p, [(3, 7), (17, 7), (17, 21)], False)
    elif n == "text":
        p.drawLine(QPointF(5, 5), QPointF(19, 5))
        p.drawLine(QPointF(12, 5), QPointF(12, 20))
        p.drawLine(QPointF(9, 20), QPointF(15, 20))
    elif n == "shape":
        p.drawRect(R(3, 9, 10, 10))
        p.drawEllipse(R(10, 3, 11, 11))
    elif n == "line":
        p.drawLine(QPointF(4, 20), QPointF(20, 4))
    elif n == "gradient":
        g = QLinearGradient(3, 0, 21, 0)
        g.setColorAt(0, col)
        g.setColorAt(1, Qt.transparent)
        p.setBrush(g)
        p.drawRoundedRect(R(3, 5, 18, 14), 2, 2)
    elif n == "heal":
        p.save()
        p.translate(12, 12)
        p.rotate(45)
        p.drawRoundedRect(R(-9, -3.5, 18, 7), 3.5, 3.5)
        p.drawPoint(QPointF(-1, -1))
        p.drawPoint(QPointF(1, 1))
        p.drawPoint(QPointF(1, -1))
        p.drawPoint(QPointF(-1, 1))
        p.restore()
    elif n == "hand":
        path = QPainterPath()
        path.moveTo(8, 20)
        path.lineTo(5, 13)
        path.quadTo(5, 11, 7, 12)
        path.lineTo(8, 14)
        path.lineTo(8, 5)
        path.quadTo(9.5, 3.5, 11, 5)
        path.lineTo(11, 11)
        path.lineTo(11, 4)
        path.quadTo(12.5, 2.5, 14, 4)
        path.lineTo(14, 11)
        path.lineTo(14, 5)
        path.quadTo(15.5, 3.5, 17, 5)
        path.lineTo(17, 15)
        path.quadTo(17, 20, 13, 20)
        path.closeSubpath()
        p.drawPath(path)
    elif n == "zoom":
        p.drawEllipse(R(4, 4, 12, 12))
        p.drawLine(QPointF(14.5, 14.5), QPointF(20, 20))
    elif n == "note":
        _poly(p, [(4, 4), (20, 4), (20, 15), (15, 20), (4, 20)])
        _poly(p, [(15, 20), (15, 15), (20, 15)], False)
    elif n == "connector":
        p.drawEllipse(R(3, 15, 5, 5))
        p.drawEllipse(R(16, 4, 5, 5))
        path = QPainterPath()
        path.moveTo(7, 16)
        path.cubicTo(12, 16, 12, 8, 17, 8)
        p.drawPath(path)
    elif n == "image":
        p.drawRoundedRect(R(3, 4, 18, 16), 2, 2)
        _poly(p, [(3, 17), (9, 11), (14, 16), (17, 13), (21, 17)], False)
        p.drawEllipse(R(14, 7, 3, 3))
    elif n == "undo":
        path = QPainterPath()
        path.moveTo(8, 9)
        path.lineTo(15, 9)
        path.quadTo(21, 9, 21, 14.5)
        path.quadTo(21, 20, 15, 20)
        path.lineTo(9, 20)
        p.drawPath(path)
        _poly(p, [(11, 5), (7, 9), (11, 13)], False)
    elif n == "redo":
        path = QPainterPath()
        path.moveTo(16, 9)
        path.lineTo(9, 9)
        path.quadTo(3, 9, 3, 14.5)
        path.quadTo(3, 20, 9, 20)
        path.lineTo(15, 20)
        p.drawPath(path)
        _poly(p, [(13, 5), (17, 9), (13, 13)], False)
    elif n == "plus":
        p.drawLine(QPointF(12, 5), QPointF(12, 19))
        p.drawLine(QPointF(5, 12), QPointF(19, 12))
    elif n == "minus":
        p.drawLine(QPointF(5, 12), QPointF(19, 12))
    elif n == "trash":
        p.drawLine(QPointF(4, 6), QPointF(20, 6))
        _poly(p, [(6, 6), (7, 20), (17, 20), (18, 6)], False)
        _poly(p, [(9, 6), (9, 3.5), (15, 3.5), (15, 6)], False)
    elif n == "copy":
        p.drawRoundedRect(R(8, 8, 12, 12), 2, 2)
        _poly(p, [(16, 8), (16, 4), (4, 4), (4, 16), (8, 16)], False)
    elif n == "eye":
        path = QPainterPath()
        path.moveTo(2, 12)
        path.quadTo(12, 2, 22, 12)
        path.quadTo(12, 22, 2, 12)
        p.drawPath(path)
        p.drawEllipse(R(9, 9, 6, 6))
    elif n == "up":
        _poly(p, [(6, 14), (12, 8), (18, 14)], False)
    elif n == "down":
        _poly(p, [(6, 10), (12, 16), (18, 10)], False)
    elif n == "merge":
        _poly(p, [(6, 6), (12, 12), (18, 6)], False)
        p.drawLine(QPointF(12, 12), QPointF(12, 20))
    elif n == "magic":
        p.drawLine(QPointF(3, 21), QPointF(14, 10))
        p.drawLine(QPointF(12, 8), QPointF(16, 12))
        for (x, y, s) in ((18, 4, 2.5), (20, 11, 1.6), (11, 3, 1.6)):
            p.drawLine(QPointF(x - s, y), QPointF(x + s, y))
            p.drawLine(QPointF(x, y - s), QPointF(x, y + s))
    elif n == "open":
        _poly(p, [(3, 19), (3, 5), (9, 5), (11, 7), (19, 7), (19, 10)], False)
        _poly(p, [(3, 19), (6, 10), (22, 10), (19, 19)])
    elif n == "save":
        _poly(p, [(4, 4), (17, 4), (20, 7), (20, 20), (4, 20)])
        p.drawRect(R(8, 4, 8, 5))
        p.drawRect(R(7, 13, 10, 7))
    elif n == "export":
        p.drawLine(QPointF(12, 15), QPointF(12, 3))
        _poly(p, [(7, 8), (12, 3), (17, 8)], False)
        _poly(p, [(4, 13), (4, 20), (20, 20), (20, 13)], False)
    elif n == "compare":
        p.drawRoundedRect(R(3, 5, 18, 14), 2, 2)
        p.drawLine(QPointF(12, 3), QPointF(12, 21))
        p.setBrush(col)
        p.drawRect(R(3, 5, 9, 14))
    elif n == "rotate":
        path = QPainterPath()
        path.arcMoveTo(R(4, 4, 16, 16), 90)
        path.arcTo(R(4, 4, 16, 16), 90, 270)
        p.drawPath(path)
        _poly(p, [(9, 1.5), (12, 4), (9, 6.5)], False)
    elif n == "flip":
        p.drawLine(QPointF(12, 3), QPointF(12, 21))
        _poly(p, [(9, 6), (3, 18), (9, 18)])
        _poly(p, [(15, 6), (21, 18), (15, 18)])
    elif n == "layers":
        _poly(p, [(12, 4), (21, 9), (12, 14), (3, 9)])
        _poly(p, [(3, 13), (12, 18), (21, 13)], False)
    elif n == "pen":
        _poly(p, [(12, 3), (18, 11), (14, 20), (10, 20), (6, 11)])
        p.drawLine(QPointF(12, 3), QPointF(12, 12))
    elif n == "star":
        import math
        pts = []
        for i in range(10):
            r = 9 if i % 2 == 0 else 4
            a = -math.pi / 2 + i * math.pi / 5
            pts.append((12 + r * math.cos(a), 12.5 + r * math.sin(a)))
        _poly(p, pts)
    elif n == "settings":
        p.drawEllipse(R(9, 9, 6, 6))
        import math
        for i in range(8):
            a = i * math.pi / 4
            p.drawLine(QPointF(12 + 6 * math.cos(a), 12 + 6 * math.sin(a)),
                       QPointF(12 + 9 * math.cos(a), 12 + 9 * math.sin(a)))
        p.drawEllipse(R(6, 6, 12, 12))
    elif n == "batch":
        p.drawRoundedRect(R(7, 7, 14, 12), 2, 2)
        _poly(p, [(5, 17), (3, 17), (3, 5), (17, 5), (17, 7)], False)
    elif n == "palette":
        path = QPainterPath()
        path.addEllipse(R(3, 3, 18, 18))
        p.drawPath(path)
        for (x, y) in ((8, 9), (12, 7), (16, 9), (16, 14)):
            p.drawEllipse(R(x - 1, y - 1, 2, 2))
    elif n == "subject":
        p.drawEllipse(R(9, 4, 6, 6))
        path = QPainterPath()
        path.moveTo(5, 20)
        path.quadTo(5, 12, 12, 12)
        path.quadTo(19, 12, 19, 20)
        p.drawPath(path)
        pen = p.pen()
        pen.setStyle(Qt.DotLine)
        p.setPen(pen)
        p.drawRoundedRect(R(2, 2, 20, 20), 3, 3)
    elif n == "theme":
        path = QPainterPath()
        path.addEllipse(R(4, 4, 16, 16))
        p.drawPath(path)
        p.setBrush(col)
        p.drawPie(R(4, 4, 16, 16), 90 * 16, 180 * 16)
    elif n == "grid":
        for v in (4, 12, 20):
            p.drawLine(QPointF(v, 4), QPointF(v, 20))
            p.drawLine(QPointF(4, v), QPointF(20, v))
    elif n == "fit":
        for (a, b, c, d, e, f) in ((3, 8, 3, 3, 8, 3), (16, 3, 21, 3, 21, 8), (21, 16, 21, 21, 16, 21), (8, 21, 3, 21, 3, 16)):
            _poly(p, [(a, b), (c, d), (e, f)], False)
    else:
        p.drawEllipse(R(5, 5, 14, 14))


def app_icon():
    pm = QPixmap(256, 256)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    g = QLinearGradient(0, 0, 256, 256)
    g.setColorAt(0, QColor(ACCENT))
    g.setColorAt(1, QColor(ACCENT2))
    p.setBrush(g)
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(QRectF(12, 12, 232, 232), 56, 56)
    p.setBrush(QColor(255, 255, 255, 235))
    s = 34
    for (x, y) in ((0, 0), (1, 0), (2, 0), (0, 1), (2, 1), (0, 2), (1, 2), (2, 2)):
        p.drawRoundedRect(QRectF(71 + x * (s + 6), 71 + y * (s + 6), s, s), 7, 7)
    p.setBrush(QColor(255, 255, 255, 120))
    p.drawRoundedRect(QRectF(71 + (s + 6), 71 + (s + 6), s, s), 7, 7)
    p.end()
    return QIcon(pm)
