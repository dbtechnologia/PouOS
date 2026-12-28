import os, sys
os.environ["QT_QPA_PLATFORM"] = "offscreen"
src = open(sys.argv[1]).read()
g = {"__name__": "rendu"}
exec(compile(src, "bt", "exec"), g)
from PyQt6.QtWidgets import QApplication, QTabWidget, QAbstractScrollArea
app = QApplication.instance() or QApplication([])
g["tous_installes"] = lambda: {"firefox": "1", "vlc": "3"}; g["installes"] = lambda: {"firefox": "1"}
w = g["Fenetre"]("audio")
for W in (int(a) for a in sys.argv[2:]):
    w.resize(W, 560); w.show()
    for _ in range(20): app.processEvents()
    print(W, "min", w.minimumSizeHint().width())
    for i in range(w.onglets.count()):
        w.onglets.setCurrentIndex(i)
        for _ in range(10): app.processEvents()
        for z in w.findChildren(QAbstractScrollArea):
            if z.isVisible() and z.horizontalScrollBar().maximum() > 0:
                print(W, "onglet", i, type(z).__name__, z.objectName(), "hbar", z.horizontalScrollBar().maximum())
        w.grab().save("bt-%d-%d.png" % (W, i))
print("fin")
