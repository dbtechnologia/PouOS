import sys
p = sys.argv[1]; s = open(p).read()
def rep(a, b):
    global s
    assert s.count(a) == 1, (a[:80], s.count(a))
    s = s.replace(a, b)

# --- textes
rep('''    "options": ["Options", "Opções", "Opções", "Opciones", "Opzioni", "Optionen", "Opcje", "オプション", "Options"],''',
'''    "options": ["Options", "Opções", "Opções", "Opciones", "Opzioni", "Optionen", "Opcje", "オプション", "Options"],
    "volume": ["Volume", "Volume", "Volume", "Volumen", "Volume", "Lautstärke", "Głośność", "音量", "Volume"],
    "amplif": ["Renfort +20 dB", "Reforço +20 dB", "Reforço +20 dB", "Refuerzo +20 dB", "Amplifica +20 dB", "Verstärkung +20 dB", "Wzmocnienie +20 dB", "+20 dB ブースト", "+20 dB Boost"],
    "finalise": ["Finalisation…", "Finalizando…", "A finalizar…", "Finalizando…", "Finalizzazione…", "Wird abgeschlossen…", "Kończenie…", "仕上げ中…", "Finishing…"],
    "satur": ["Saturation : baissez le volume", "Saturação: baixe o volume", "Saturação: baixe o volume", "Saturación: baje el volumen", "Saturazione: abbassa il volume", "Übersteuerung: Lautstärke verringern", "Przesterowanie: zmniejsz głośność", "クリッピング:音量を下げてください", "Clipping: lower the volume"],''')
# nom de fichier sûr (sans apostrophe)
rep('''    "nom": ["Enregistrement de l'écran %s",''', '''    "nom": ["Enregistrement écran %s",''')

# --- enregistrement robuste
rep('''        self.fichier = os.path.join(dossier_videos(), t("nom") % time.strftime("%Y-%m-%d %H.%M.%S") + ".mov")''',
'''        nom = re.sub(r"[\\\\/:*?\\"<>|'’]", "", t("nom") % time.strftime("%Y-%m-%d %H.%M.%S"))
        self.fichier = os.path.join(dossier_videos(), nom + ".mov")
        # pendant l'enregistrement : .mov fragmenté (lisible même si tout s'arrête net), remis en .mov classique à la fin
        self.brut = os.path.join(os.path.dirname(self.fichier), "." + nom + ".partiel.mov")''')
rep('''            cmd += ["-f", "s16le", "-ar", "48000", "-ac", "2", "-thread_queue_size", "4096", "-i", self.fifo]
        cmd += ["-c:v", "libx264", "-preset", "ultrafast" if leger else "veryfast", "-crf", "23", "-pix_fmt", "yuv420p"]
        if self.sons:
            cmd += ["-c:a", "aac", "-b:a", "160k", "-shortest"]
        cmd += ["-movflags", "+faststart", self.fichier]''',
'''            cmd += ["-f", "s16le", "-ar", "48000", "-ac", "2", "-thread_queue_size", "4096", "-use_wallclock_as_timestamps", "1",
                    "-i", self.fifo]
        cmd += ["-c:v", "libx264", "-preset", "ultrafast" if leger else "veryfast", "-tune", "zerolatency", "-crf", "23",
                "-pix_fmt", "yuv420p", "-profile:v", "high", "-g", "60"]
        if self.sons:
            # son jamais coupé : trous comblés par du silence, aucune coupe de la vidéo (plus de « -shortest »)
            cmd += ["-af", "aresample=async=1000:first_pts=0", "-c:a", "aac", "-b:a", "160k", "-ar", "48000"]
        cmd += ["-movflags", "+frag_keyframe+empty_moov+default_base_moof", "-f", "mov", self.brut]''')
rep('''    def arreter(self):
        if self.ff and self.ff.poll() is None:
            try:
                self.ff.stdin.write(b"q"); self.ff.stdin.flush()
            except OSError:
                pass
        if self.parec:
            time.sleep(0.3)
            self.parec.terminate()
        ok = False
        if self.ff:
            try:
                self.ff.wait(30)
            except subprocess.TimeoutExpired:
                self.ff.kill()
            ok = self.ff.returncode in (0, 255) and os.path.exists(self.fichier) and os.path.getsize(self.fichier) > 0''',
'''    def arreter(self, attente=None):
        if self.ff and self.ff.poll() is None:
            try:
                self.ff.stdin.write(b"q"); self.ff.stdin.flush()
            except OSError:
                pass
        ok = False
        if self.ff:
            # ffmpeg termine l'encodage de ce qui reste (PC lent : peut prendre du temps) ; tué seulement s'il ne progresse plus
            taille, immobile = -1, 0
            while self.ff.poll() is None and immobile < 60:
                time.sleep(0.5)
                if attente:
                    attente()
                tl = os.path.getsize(self.brut) if os.path.exists(self.brut) else 0
                immobile = immobile + 1 if tl == taille else 0
                taille = tl
            if self.ff.poll() is None:
                self.ff.kill(); self.ff.wait()
        if self.parec:
            self.parec.terminate()
            try:
                self.parec.wait(3)
            except subprocess.TimeoutExpired:
                self.parec.kill()
        if os.path.exists(self.brut) and os.path.getsize(self.brut) > 0:
            # .mov classique (index au début) : s'ouvre dans tous les lecteurs ; sinon le .mov fragmenté est gardé tel quel
            r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", self.brut, "-c", "copy",
                                "-movflags", "+faststart", self.fichier], capture_output=True)
            if r.returncode == 0 and valide(self.fichier):
                os.unlink(self.brut)
            else:
                os.replace(self.brut, self.fichier)
            ok = valide(self.fichier)''')
rep('''def dossier_videos():''', '''def valide(f):
    """Vrai si le fichier contient bien une piste vidéo lisible (ffprobe)."""
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                            "stream=nb_read_packets", "-of", "csv=p=0", f], capture_output=True, text=True, timeout=120)
        return r.returncode == 0 and int((r.stdout.strip() or "0").split(",")[0]) > 0
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return False


def sombre_systeme(app):
    """Thème clair/sombre de pouOS : palette Qt (Plasma), sinon réglage GTK (XFCE)."""
    try:
        if app.palette().window().color().lightness() < 128:
            return True
    except Exception:
        pass
    for f in ("~/.config/gtk-3.0/settings.ini", "~/.config/gtk-4.0/settings.ini"):
        try:
            if re.search(r"gtk-application-prefer-dark-theme\\s*=\\s*(1|true)", open(os.path.expanduser(f)).read()):
                return True
        except OSError:
            pass
    x = sh("xfconf-query", "-c", "xsettings", "-p", "/Net/ThemeName", timeout=3)
    return "dark" in x.lower() or "sombre" in x.lower()


def dossier_videos():''')

# --- interface : thème, icônes dessinées, sons avec VU/volume/+20 dB
rep('''    from PyQt6.QtCore import Qt, QRect, QTimer, QPoint
    from PyQt6.QtGui import QColor, QGuiApplication, QIcon, QPainter, QPen
    from PyQt6.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QMenu, QToolButton, QWidget''',
'''    from PyQt6.QtCore import Qt, QRect, QTimer, QPoint, QPointF, QRectF, QProcess, QSize
    from PyQt6.QtGui import QColor, QGuiApplication, QIcon, QPainter, QPen, QPixmap, QPainterPath
    from PyQt6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QVBoxLayout, QLabel, QMenu, QToolButton, QWidget,
                                 QCheckBox, QSlider, QWidgetAction)
    import json, struct''')
rep('''    def icone(*noms):
        for n in noms:
            i = QIcon.fromTheme(n)
            if not i.isNull():
                return i
        return QIcon()
''', '''    SOMBRE = [sombre_systeme(app)]

    def couleur_texte():
        return QColor("#F5F5F7") if SOMBRE[0] else QColor("#1D1D1F")

    def dessin(nom):
        """Icônes de la barre, dessinées dans la couleur du thème (toujours présentes, nettes à toute échelle)."""
        pm = QPixmap(48, 48); pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = couleur_texte(); p.setPen(QPen(c, 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        if nom == "fermer":
            p.drawEllipse(QRectF(8, 8, 32, 32)); p.drawLine(18, 18, 30, 30); p.drawLine(30, 18, 18, 30)
        elif nom == "ecran":
            p.drawRoundedRect(QRectF(5, 9, 38, 26), 3, 3); p.drawLine(18, 41, 30, 41); p.drawLine(24, 35, 24, 41)
            p.setBrush(c); p.drawRect(QRectF(10, 14, 28, 16))
        elif nom == "fenetre":
            p.drawRoundedRect(QRectF(6, 10, 36, 28), 3, 3); p.drawLine(6, 17, 42, 17)
            p.setBrush(c); [p.drawEllipse(QPointF(x, 13.5), 1.4, 1.4) for x in (11, 16, 21)]
        elif nom == "region":
            p.setPen(QPen(c, 3, Qt.PenStyle.DashLine)); p.drawRect(QRectF(8, 10, 32, 26))
            p.setPen(QPen(c, 3)); p.drawLine(4, 10, 12, 10); p.drawLine(8, 6, 8, 14)
        elif nom == "moniteur":
            p.drawRoundedRect(QRectF(3, 12, 22, 16), 2, 2); p.drawRoundedRect(QRectF(23, 8, 22, 18), 2, 2)
            p.drawLine(29, 32, 39, 32)
        elif nom == "son":
            p.drawRoundedRect(QRectF(18, 6, 12, 22), 6, 6); p.drawArc(QRectF(11, 14, 26, 22), 180 * 16, 180 * 16)
            p.drawLine(24, 36, 24, 42); p.drawLine(17, 42, 31, 42)
        elif nom == "options":
            p.setBrush(c); [p.drawEllipse(QPointF(x, 24), 3.2, 3.2) for x in (12, 24, 36)]
        p.end()
        return QIcon(pm)
''')
rep('''            self.setObjectName("barre")
            self.setStyleSheet("""
                #barre { background: rgba(246,246,246,0.97); border: 1px solid rgba(0,0,0,0.18); border-radius: 12px; }
                QToolButton { border: none; border-radius: 7px; padding: 5px 9px; color: #1d1d1f; font-size: 12px; }
                QToolButton:hover { background: rgba(0,0,0,0.07); }
                QToolButton:checked { background: rgba(0,122,255,0.16); color: #0060df; }
                QToolButton#rec { background: #007AFF; color: white; font-weight: 600; padding: 5px 16px; }
                QToolButton#rec:hover { background: #0069d9; }
                QFrame#sep { background: rgba(0,0,0,0.15); }
                QLabel { color: #1d1d1f; }""")
            h = QHBoxLayout(self); h.setContentsMargins(8, 6, 8, 6); h.setSpacing(4)
            fermer = QToolButton(); fermer.setIcon(icone("window-close", "dialog-close")); fermer.setToolTip(t("annuler"))''',
'''            self.setObjectName("barre")
            self.appliquer_theme()
            h = QHBoxLayout(self); h.setContentsMargins(8, 6, 8, 6); h.setSpacing(4)
            fermer = QToolButton(); fermer.setObjectName("ic_fermer"); fermer.setIcon(dessin("fermer")); fermer.setToolTip(t("annuler"))''')
rep('''            for m, ics in (("ecran", ("view-fullscreen", "video-display")), ("fenetre", ("window", "window-new")),
                           ("region", ("select-rectangular", "transform-crop")), ("moniteur", ("video-display", "monitor"))):
                b = QToolButton(); b.setText(t(m)); b.setIcon(icone(*ics)); b.setCheckable(True)''',
'''            for m in ("ecran", "fenetre", "region", "moniteur"):
                b = QToolButton(); b.setText(t(m)); b.setIcon(dessin(m)); b.setIconSize(QSize(24, 24)); b.setCheckable(True)''')
rep('''            self.b_son = QToolButton(); self.b_son.setText(t("son") + " ▾"); self.b_son.setIcon(icone("audio-input-microphone", "audio-volume-high"))''',
'''            self.b_son = QToolButton(); self.b_son.setText(t("son") + " ▾"); self.b_son.setIcon(dessin("son")); self.b_son.setIconSize(QSize(24, 24))''')
rep('''            self.b_opt = QToolButton(); self.b_opt.setText(t("options") + " ▾"); self.b_opt.setIcon(icone("configure", "preferences-system"))''',
'''            self.b_opt = QToolButton(); self.b_opt.setText(t("options") + " ▾"); self.b_opt.setIcon(dessin("options")); self.b_opt.setIconSize(QSize(24, 24))''')
rep('''        def sep(self, h):''', '''        def appliquer_theme(self):
            if SOMBRE[0]:
                self.setStyleSheet("""
                #barre { background: rgba(40,40,42,0.97); border: 1px solid rgba(255,255,255,0.16); border-radius: 12px; }
                QToolButton { border: none; border-radius: 7px; padding: 5px 9px; color: #f5f5f7; font-size: 12px; }
                QToolButton:hover { background: rgba(255,255,255,0.10); }
                QToolButton:checked { background: rgba(10,132,255,0.30); color: #ffffff; }
                QToolButton#rec { background: #0A84FF; color: white; font-weight: 600; padding: 5px 16px; }
                QToolButton#rec:hover { background: #409cff; }
                QFrame#sep { background: rgba(255,255,255,0.18); }
                QLabel, QCheckBox { color: #f5f5f7; }
                QMenu { background: #2c2c2e; color: #f5f5f7; border: 1px solid rgba(255,255,255,0.15); }
                QMenu::item:selected { background: #0A84FF; }""")
            else:
                self.setStyleSheet("""
                #barre { background: rgba(246,246,246,0.97); border: 1px solid rgba(0,0,0,0.18); border-radius: 12px; }
                QToolButton { border: none; border-radius: 7px; padding: 5px 9px; color: #1d1d1f; font-size: 12px; }
                QToolButton:hover { background: rgba(0,0,0,0.07); }
                QToolButton:checked { background: rgba(0,122,255,0.16); color: #0060df; }
                QToolButton#rec { background: #007AFF; color: white; font-weight: 600; padding: 5px 16px; }
                QToolButton#rec:hover { background: #0069d9; }
                QFrame#sep { background: rgba(0,0,0,0.15); }
                QLabel, QCheckBox { color: #1d1d1f; }
                QMenu { background: #f6f6f6; color: #1d1d1f; border: 1px solid rgba(0,0,0,0.15); }
                QMenu::item:selected { background: #007AFF; color: white; }""")

        def changeEvent(self, e):
            # thème changé pendant que la barre est ouverte : couleurs et icônes suivent aussitôt
            if e.type() in (e.Type.PaletteChange, e.Type.ApplicationPaletteChange, e.Type.StyleChange):
                s_ = sombre_systeme(app)
                if s_ != SOMBRE[0]:
                    SOMBRE[0] = s_; self.appliquer_theme(); self.reicones()
            super().changeEvent(e)

        def reicones(self):
            for m, b in self.modes.items():
                b.setIcon(dessin(m))
            self.b_son.setIcon(dessin("son")); self.b_opt.setIcon(dessin("options"))
            f = self.findChild(QToolButton, "ic_fermer")
            if f:
                f.setIcon(dessin("fermer"))

        def sep(self, h):''')

# menu des sons : une ligne par source (case, niveau en direct, volume, +20 dB pour les entrées)
rep('''        def remplir_sons(self):
            self.menu_son.clear(); self.choix_son = {}
            aucun = self.menu_son.addAction(t("aucun_son")); aucun.setCheckable(True)
            self.menu_son.addSeparator()
            for i, (n, d) in enumerate(sources_son()):
                a = self.menu_son.addAction(d); a.setCheckable(True)
                a.setChecked(i == 0 and n.endswith(".monitor"))   # par défaut : son du système
                self.choix_son[n] = a
                a.toggled.connect(lambda v: v and aucun.setChecked(False))
            aucun.setChecked(not any(a.isChecked() for a in self.choix_son.values()))
            aucun.toggled.connect(lambda v: v and [a.setChecked(False) for a in self.choix_son.values()])''',
'''        def remplir_sons(self):
            self.menu_son.clear(); self.choix_son = {}; self.vus = []
            aucun = self.menu_son.addAction(t("aucun_son")); aucun.setCheckable(True)
            self.menu_son.addSeparator()
            try:
                amp = {e["source"]: e for e in json.loads(sh("pou-amplificateur", "etat") or "[]")}
            except (ValueError, KeyError, TypeError):
                amp = {}
            for i, (n, d) in enumerate(sources_son()):
                w = QWidget(); v = QVBoxLayout(w); v.setContentsMargins(10, 4, 10, 4); v.setSpacing(2)
                cb = QCheckBox(d); cb.setChecked(i == 0 and n.endswith(".monitor"))   # par défaut : son du système
                v.addWidget(cb)
                l2 = QHBoxLayout(); l2.setSpacing(8)
                vu = Vu(n); self.vus.append(vu); l2.addWidget(vu)
                sl = QSlider(Qt.Orientation.Horizontal); sl.setRange(0, 150); sl.setFixedWidth(120); sl.setToolTip(t("volume"))
                m_ = re.search(r"(\\d+)%", sh("pactl", "get-source-volume", n))
                sl.setValue(int(m_.group(1)) if m_ else 100)
                if n in amp:
                    if amp[n].get("actif"):
                        sl.setValue(int(round(100 * 10 ** (amp[n].get("base_db", 0.0) / 60.0))))
                    sl.valueChanged.connect(lambda val, n_=n: sh("pou-amplificateur", "volume", n_, str(val)))
                else:
                    sl.valueChanged.connect(lambda val, n_=n: sh("pactl", "set-source-volume", n_, "%d%%" % val))
                l2.addWidget(sl)
                if n in amp:   # vraie entrée (micro, ligne) : renfort +20 dB
                    bo = QCheckBox(t("amplif")); bo.setChecked(bool(amp[n].get("actif")))
                    bo.toggled.connect(lambda on, n_=n: sh("pou-amplificateur", "activer" if on else "desactiver", n_))
                    l2.addWidget(bo)
                l2.addStretch(1); v.addLayout(l2)
                act = QWidgetAction(self.menu_son); act.setDefaultWidget(w); self.menu_son.addAction(act)
                cb.setCheckable(True)
                self.choix_son[n] = cb
                cb.toggled.connect(lambda val: val and aucun.setChecked(False))
            aucun.setChecked(not any(a.isChecked() for a in self.choix_son.values()))
            aucun.toggled.connect(lambda val: val and [a.setChecked(False) for a in self.choix_son.values()])
            self.menu_son.aboutToShow.connect(lambda: [x.demarrer() for x in self.vus])
            self.menu_son.aboutToHide.connect(lambda: [x.arreter() for x in self.vus])''')

# VU
rep('''    class Selection(QWidget):''', '''    class Vu(QWidget):
        """Niveau en direct d'une source (crête) ; rouge + bulle d'aide en cas de saturation. parec mono 200 Hz : léger."""
        def __init__(self, source, largeur=110):
            super().__init__()
            self.source, self.niv, self.clip_t, self.p = source, 0.0, 0.0, None
            self.setFixedSize(largeur, 10)
            self.tm = QTimer(self); self.tm.timeout.connect(self.decroitre)

        def demarrer(self):
            if self.p is not None:
                return
            self.p = QProcess(self); self.p.readyReadStandardOutput.connect(self.lire)
            self.p.start("parec", ["-d", self.source, "--raw", "--format=float32le", "--channels=1", "--rate=200", "--latency-msec=50"])
            self.tm.start(50)

        def arreter(self):
            self.tm.stop()
            if self.p is not None:
                self.p.kill(); self.p.waitForFinished(500); self.p = None
            self.niv = 0.0; self.update()

        def lire(self):
            b = bytes(self.p.readAllStandardOutput()); n = len(b) // 4
            if n:
                pic = max(abs(x) for x in struct.unpack("<%df" % n, b[:n * 4]))
                self.niv = max(self.niv, min(1.0, pic))
                if pic >= 0.98:
                    self.clip_t = time.time(); self.setToolTip(t("satur"))

        def decroitre(self):
            self.niv *= 0.82; self.update()

        def paintEvent(self, e):
            p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
            r = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
            f = couleur_texte(); f.setAlpha(45)
            p.setPen(Qt.PenStyle.NoPen); p.setBrush(f); p.drawRoundedRect(r, 4, 4)
            w = r.width() * self.niv
            if w > 1:
                c = QColor("#34C759") if self.niv < 0.7 else (QColor("#FFCC00") if self.niv < 0.95 else QColor("#FF3B30"))
                if time.time() - self.clip_t < 1.5:
                    c = QColor("#FF3B30")
                p.setBrush(c); p.drawRoundedRect(QRectF(r.x(), r.y(), w, r.height()), 4, 4)

    class Selection(QWidget):''')

# arrêt des VU avant l'enregistrement, VU du mélange pendant
rep('''        def partir(self, r):
            sons = [n for n, a in self.choix_son.items() if a.isChecked()]''', '''        def partir(self, r):
            for x in getattr(self, "vus", []):
                x.arreter()
            sons = [n for n, a in self.choix_son.items() if a.isChecked()]''')
rep('''            self.compteur = Compteur(self.stop)

        def stop(self):
            ok = self.enr.arreter() if self.enr else False
            self.fin(ok)''', '''            self.compteur = Compteur(self.stop, "pou_enregistrement.monitor" if sons else None)

        def stop(self):
            ok = self.enr.arreter(QApplication.processEvents) if self.enr else False
            self.fin(ok)''')
rep('''        def __init__(self, stop):
            super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
            self.stop_ = stop; self.t0 = time.time()''', '''        def __init__(self, stop, mix=None):
            super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
            self.stop_ = stop; self.t0 = time.time(); self.vu = None''')
rep('''            self.l = QLabel("00:00"); h.addWidget(self.l)
            b = QToolButton(); b.setText("■  " + t("arreter")); b.clicked.connect(self.arret); h.addWidget(b)''',
'''            self.l = QLabel("00:00"); h.addWidget(self.l)
            if mix:   # niveau du son enregistré (mélange des sources choisies)
                self.vu = Vu(mix, 60); h.addWidget(self.vu); QTimer.singleShot(800, self.vu.demarrer)
            self.b = b = QToolButton(); b.setText("■  " + t("arreter")); b.clicked.connect(self.arret); h.addWidget(b)''')
rep('''        def arret(self):
            self.tm.stop(); self.close(); self.stop_()''', '''        def arret(self):
            if self.vu:
                self.vu.arreter()
            self.tm.stop(); self.pt.hide(); self.b.setEnabled(False); self.l.setText(t("finalise"))
            self.adjustSize(); QApplication.processEvents()
            self.stop_(); self.close()''')
open(p, "w").write(s); print("ok", p)
