import os, sys
os.environ["QT_QPA_PLATFORM"] = "offscreen"
src = open(sys.argv[1]).read()
g = {"__name__": "rendu"}
exec(compile(src, "ap", "exec"), g)
from PyQt6.QtWidgets import QApplication, QScrollArea, QTabWidget, QListWidget, QAbstractScrollArea
app = QApplication.instance() or QApplication([])
d, _t = g["construire"]()
for W in (int(a) for a in sys.argv[2:]):
    d.resize(W, 600); d.show(); app.processEvents()
    tabs = d.findChild(QTabWidget)
    for i in range(tabs.count() if tabs else 1):
        if tabs: tabs.setCurrentIndex(i); app.processEvents()
        for z in d.findChildren(QAbstractScrollArea):
            if z.isVisible() and z.horizontalScrollBar().maximum() > 0:
                print(W, "onglet", i, type(z).__name__, "hbar", z.horizontalScrollBar().maximum())
        if tabs: d.grab().save("ap-%d-%d.png" % (W, i))
print("fin")
