import os, sys, json
os.environ["QT_QPA_PLATFORM"] = "offscreen"
src = open(sys.argv[1]).read()
g = {"__name__": "rendu"}
exec(compile(src, "reg", "exec"), g)
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QEvent
app = QApplication.instance() or QApplication([])
exec(open("rendu_pages.py").read().split("g[\"run\"] = faux_run")[0].split("app = QApplication.instance() or QApplication([])")[1])
g["run"] = faux_run
class TacheSync:
    def __init__(self, fn, cb=None):
        try: r = fn()
        except Exception as e: r = None
        if cb:
            try: cb(r)
            except Exception as e: print("cb err", e)
g["Tache"] = TacheSync
for cls in ["PageWifi","PageBluetooth","PageReseau","PagePartage","PageVpn","PageEcrans","PageSon","PageCouches","PagePerformance","PageLangue","PageSauvegarde","PageDisquesBureau","PageUtilisateurs","PageComptes"]:
    try:
        p = g[cls](None); p.resize(int(os.environ.get("LARG","480")), 600); p.show(); app.processEvents()
        for _ in range(3): app.sendPostedEvents(None, 52); app.processEvents()
        z = p.findChild(g["QScrollArea"]); c = z.widget()
        print(cls, "contenu", c.minimumSizeHint().width(), "vue", z.viewport().width(), "TROP LARGE" if c.minimumSizeHint().width() > z.viewport().width() else "ok")
        p.grab().save("all-%s.png" % cls)
    except Exception as e:
        print(cls, "ERR", e)
for cls in ("PageVpn", "PagePerformance"):
    p = g[cls](None); p.resize(int(os.environ.get("LARG","480")), 600); p.show(); app.processEvents()
    z = p.findChild(g["QScrollArea"])
    for w in z.widget().findChildren(g["QWidget"]):
        m = w.minimumSizeHint().width()
        if m > 420 and type(w).__name__ not in ("Carte",):
            print(cls, type(w).__name__, m, (w.text()[:50] if hasattr(w, "text") and callable(w.text) else ""), w.objectName())
