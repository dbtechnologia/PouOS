"""Gera os ícones PNG do aplicativo a partir do desenho em theme.app_icon()."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QSize
app = QApplication([])
from pixellab.ui import theme
ic = theme.app_icon()
for s in (16, 24, 32, 48, 64, 128, 256):
    d = os.path.join(ROOT, "data", "icons", "%dx%d" % (s, s))
    os.makedirs(d, exist_ok=True)
    ic.pixmap(QSize(s, s)).save(os.path.join(d, "pixellab.png"))
print("ícones gerados")
