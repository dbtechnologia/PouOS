import os, sys, json
os.environ["QT_QPA_PLATFORM"] = "offscreen"
src = open(sys.argv[1]).read()
g = {"__name__": "rendu"}
exec(compile(src, "reg", "exec"), g)
from PyQt6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
def faux_run(cmd, timeout=30, inp=None):
    c = " ".join(cmd)
    if "pou-sauvegarde etat" in c:
        return json.dumps({"destination": "/media/Disque externe USB Toshiba", "actif": True, "en_cours": False, "disponible": True, "dernier": "12/12/2026 10:03", "nombre": 14, "libre": 512*2**30})
    if "pou-sauvegarde disques" in c:
        return json.dumps([{"nom": "Disque externe USB Toshiba Canvio Basics 1 To", "point": "/media/Disque externe USB Toshiba", "libre": 512*2**30}])
    if "pou-persistance etat" in c:
        return json.dumps({"actif": False, "possible": True})
    if "pou-home-aide etat" in c:
        return json.dumps({"volume": True, "comptes": ["guilherme"], "prevu": True, "monte": True, "libre": 40*2**30})
    if "pou-amplificateur" in c:
        return json.dumps([{"source": "oss_input.dsp0", "description": "Microfone interno", "actif": False, "base_db": 0.0}])
    if "--format=json list sinks" in c:
        return json.dumps([{"name": "oss_output.dsp0", "description": "Saída analógica (alto-falantes internos)", "mute": False, "volume": {"front-left": {"value_percent": "80%"}}}])
    if "--format=json list sources" in c:
        return json.dumps([{"name": "oss_input.dsp0", "description": "Microfone interno", "mute": False, "volume": {"front-left": {"value_percent": "100%"}}}])
    return "pcm0: <Realtek ALC269> (play/rec) default\n" if cmd[:1] == ["cat"] else ""
g["run"] = faux_run
class TacheSync:
    def __init__(self, fn, cb=None):
        r = fn()
        if cb: cb(r)
g["Tache"] = TacheSync
for nom, cls in (("sauv", "PageSauvegarde"), ("son", "PageSon")):
    for w in (980, 640, 480):
        p = g[cls](None); p.resize(w, 600); p.show(); p.afficher(); app.processEvents(); p.resize(w, 600); app.processEvents(); app.processEvents()
        from PyQt6.QtCore import QEvent as _E
        for _ in range(3): app.sendPostedEvents(None, _E.Type.DeferredDelete.value if hasattr(_E.Type.DeferredDelete, "value") else _E.Type.DeferredDelete); app.processEvents()
        p.grab().save("%s-%d.png" % (nom, w))
        z = p.findChild(g["QScrollArea"]); print(nom, w, "hbar", z.horizontalScrollBar().maximum(), "contenu", z.widget().width(), z.viewport().width())
p = g["PageSauvegarde"](None); p.resize(480, 600); p.show(); p.afficher(); app.processEvents()
for w in p.findChildren(g["QWidget"]):
    m = w.minimumSizeHint().width()
    if m > 440: print(type(w).__name__, m, (w.text()[:40] if hasattr(w, "text") else ""))
