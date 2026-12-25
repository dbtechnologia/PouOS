"""Exporta os ícones da interface (desenhados em vetor) como arquivos SVG."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QRectF, QSize
from PyQt5.QtGui import QPainter, QColor, QPen
from PyQt5.QtCore import Qt
from PyQt5.QtSvg import QSvgGenerator
app = QApplication([])
from pixellab.ui import theme
names = ["home", "editor", "photos", "board", "create", "move", "select", "brush", "pencil", "eraser", "fill", "picker",
         "rect_sel", "ellipse_sel", "wand", "lasso", "crop", "text", "shape", "line", "gradient", "heal", "hand", "zoom",
         "note", "connector", "image", "undo", "redo", "plus", "minus", "trash", "copy", "eye", "up", "down", "merge",
         "magic", "open", "save", "export", "compare", "rotate", "flip", "layers", "pen", "star", "settings", "batch",
         "palette", "subject", "theme", "grid", "fit"]
out = os.path.join(ROOT, "data", "icons", "ui")
os.makedirs(out, exist_ok=True)
for n in names:
    g = QSvgGenerator()
    g.setFileName(os.path.join(out, n + ".svg"))
    g.setSize(QSize(24, 24))
    g.setViewBox(QRectF(0, 0, 24, 24))
    g.setTitle("PixelLab — " + n)
    p = QPainter(g)
    p.setRenderHint(QPainter.Antialiasing)
    col = QColor("#1d1d24")
    p.setPen(QPen(col, 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    theme._draw(p, n, col)
    p.end()
print(len(names), "ícones SVG em", out)
