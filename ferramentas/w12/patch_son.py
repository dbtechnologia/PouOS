import sys
p = sys.argv[1]; s = open(p).read()
def rep(a, b, n=1):
    global s
    assert s.count(a) == n, (a[:70], s.count(a))
    s = s.replace(a, b)

# textes (fr, ptbr, pt(=), es, it, de, pl, ja, en)
rep(''' "muet": ["Muet", "Mudo", "=", "Silenciar", "Muto", "Stumm", "Wycisz", "ミュート", "Mute"],''',
''' "muet": ["Muet", "Mudo", "=", "Silenciar", "Muto", "Stumm", "Wycisz", "ミュート", "Mute"],
 "amplif_tip": ["Renfort de +20 dB sur cette entrée (gain logiciel exact, mémorisé pour cette entrée). Surveillez le niveau : rouge = saturation.",
                "Reforço de +20 dB nesta entrada (ganho por software exato, lembrado para esta entrada). Observe o nível: vermelho = saturação.",
                "Reforço de +20 dB nesta entrada (ganho por software exato, memorizado para esta entrada). Observe o nível: vermelho = saturação.",
                "Refuerzo de +20 dB en esta entrada (ganancia por software exacta, recordada para esta entrada). Vigile el nivel: rojo = saturación.",
                "Amplificazione di +20 dB su questo ingresso (guadagno software esatto, memorizzato per questo ingresso). Controlla il livello: rosso = saturazione.",
                "Verstärkung um +20 dB für diesen Eingang (exakte Software-Verstärkung, für diesen Eingang gespeichert). Pegel beachten: Rot = Übersteuerung.",
                "Wzmocnienie +20 dB dla tego wejścia (dokładne wzmocnienie programowe, zapamiętane dla tego wejścia). Obserwuj poziom: czerwony = przesterowanie.",
                "この入力を +20 dB ブースト(正確なソフトウェアゲイン、この入力ごとに記憶)。レベルに注意:赤 = クリッピング。",
                "+20 dB boost on this input (exact software gain, remembered for this input). Watch the level: red = clipping."],
 "niveau": ["Niveau", "Nível", "=", "Nivel", "Livello", "Pegel", "Poziom", "レベル", "Level"],
 "satur": ["Saturation", "Saturação", "=", "Saturación", "Saturazione", "Übersteuerung", "Przesterowanie", "クリッピング", "Clipping"],''')

# VU-mètre
rep('''class PageSon(Page):''', '''class VuMetre(QWidget):
    """Niveau d'entrée en temps réel (crête), alerte rouge en cas de saturation. Lecture légère : parec mono 200 Hz."""
    def __init__(self, source):
        super().__init__()
        self.source, self.niv, self.clip_t = source, 0.0, 0.0
        self.setFixedSize(110, 10); self.setToolTip(t("niveau"))
        from PyQt6.QtCore import QProcess
        self.p = QProcess(self)
        self.p.readyReadStandardOutput.connect(self.lire)
        self.p.start("parec", ["-d", source, "--raw", "--format=float32le", "--channels=1", "--rate=200", "--latency-msec=50"])
        self.tm = QTimer(self); self.tm.timeout.connect(self.decroitre); self.tm.start(50)

    def lire(self):
        import struct
        b = bytes(self.p.readAllStandardOutput())
        n = len(b) // 4
        if n:
            pic = max(abs(x) for x in struct.unpack("<%df" % n, b[:n * 4]))
            self.niv = max(self.niv, min(1.0, pic))
            if pic >= 0.98:
                self.clip_t = time.time()
                self.setToolTip(t("satur"))

    def decroitre(self):
        self.niv *= 0.82; self.update()

    def arreter(self):
        self.tm.stop()
        if self.p.state() != self.p.ProcessState.NotRunning:
            self.p.kill(); self.p.waitForFinished(500)

    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        fond = self.palette().color(self.foregroundRole()); fond.setAlpha(40)
        p.setPen(Qt.PenStyle.NoPen); p.setBrush(fond); p.drawRoundedRect(r, 4, 4)
        w = r.width() * self.niv
        if w > 1:
            c = QColor("#34C759") if self.niv < 0.7 else (QColor("#FFCC00") if self.niv < 0.95 else QColor("#FF3B30"))
            if time.time() - self.clip_t < 1.5:
                c = QColor("#FF3B30")
            p.setBrush(c); p.drawRoundedRect(QRectF(r.x(), r.y(), w, r.height()), 4, 4)


class PageSon(Page):''')

# arrêt des VU quand la page est masquée ou reconstruite
rep('''        self.tm = QTimer(self); self.tm.timeout.connect(lambda: self.visible_ and not self.glisse and self.afficher()); self.tm.start(2500)
        self.glisse = False
''', '''        self.tm = QTimer(self); self.tm.timeout.connect(lambda: self.visible_ and not self.glisse and self.afficher()); self.tm.start(2500)
        self.glisse = False
        self.vus = []; self.amplif = {}

    def arreter_vus(self):
        for v in self.vus:
            v.arreter()
        self.vus = []

    def hideEvent(self, e):
        self.arreter_vus(); self.empreinte = None; super().hideEvent(e)
''')
rep('''            return (pactl_json("list", "sinks"), pactl_json("list", "sources"),''',
'''            try:
                amp = {e["source"]: e for e in json.loads(run(["pou-amplificateur", "etat"], 10) or "[]")}
            except (ValueError, KeyError, TypeError):
                amp = {}
            self.amplif = amp
            return (pactl_json("list", "sinks"), pactl_json("list", "sources"),''')
rep('''        self.remplir(self.carte_out, sinks, ds, "sink")
''', '''        self.remplir(self.carte_out, sinks, ds, "sink")
        self.arreter_vus()
''')
rep('''            sl = QSlider(Qt.Orientation.Horizontal); sl.setRange(0, 100); sl.setValue(min(100, pct)); sl.setFixedWidth(180)
            sl.sliderPressed.connect(lambda: setattr(self, "glisse", True))
            sl.sliderReleased.connect(lambda: setattr(self, "glisse", False))
            sl.valueChanged.connect(lambda v, n=nom, g=genre: run(["pactl", "set-%s-volume" % g, n, "%d%%" % v], 5))
            w = ligne(desc, "", rb, [QLabel(t("volume")), sl, QLabel(t("muet")), mu])
            carte.ajouter(w)''', '''            sl = QSlider(Qt.Orientation.Horizontal); sl.setRange(0, 100); sl.setValue(min(100, pct)); sl.setFixedWidth(180)
            sl.sliderPressed.connect(lambda: setattr(self, "glisse", True))
            sl.sliderReleased.connect(lambda: setattr(self, "glisse", False))
            amp = self.amplif.get(nom) if genre == "source" else None
            if amp is not None:
                # entrée : le curseur règle le niveau de base, le renfort +20 dB s'ajoute par-dessus (pou-amplificateur)
                if amp.get("actif"):
                    sl.setValue(min(100, int(round(100 * 10 ** (amp.get("base_db", 0.0) / 60.0)))))
                sl.valueChanged.connect(lambda v, n=nom: run(["pou-amplificateur", "volume", n, str(v)], 5))
            else:
                sl.valueChanged.connect(lambda v, n=nom, g=genre: run(["pactl", "set-%s-volume" % g, n, "%d%%" % v], 5))
            droite = [QLabel(t("volume")), sl, QLabel(t("muet")), mu]
            if amp is not None:
                vu = VuMetre(nom); self.vus.append(vu)
                bo = Interrupteur(bool(amp.get("actif"))); bo.setToolTip(t("amplif_tip"))
                bo.clicked.connect(lambda on, n=nom: Tache(lambda: run(["pou-amplificateur", "activer" if on else "desactiver", n], 10),
                                                          lambda _: setattr(self, "empreinte", None)))
                lb = QLabel("+20 dB"); lb.setToolTip(t("amplif_tip"))
                droite = [vu] + droite + [lb, bo]
            w = ligne(desc, "", rb, droite)
            carte.ajouter(w)''')
open(p, "w").write(s); print("ok", p)
