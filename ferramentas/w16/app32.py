#!/usr/local/bin/python3.12
"""pouOS — Apparence (comme Réglages Système > Apparence / Fond d'écran du Mac).

  pou-apparence                fenêtre : clair/sombre/auto, couleur d'accent,
                               taille de l'affichage, fond d'écran (fixe ou dynamique)
  pou-apparence --taille T     applique une taille : grande | moyenne | petite | minimale
  pou-apparence --dynamique    service de session : fond dynamique et thème auto
                               selon l'heure (aube, jour, crépuscule, nuit)
Préférences : ~/Library/Preferences/org.pouos.apparence.plist
"""
import datetime, glob, json, os, plistlib, subprocess, sys
from PyQt6.QtCore import Qt, QTimer, QSize
from PyQt6.QtGui import QIcon, QPixmap, QColor
from PyQt6.QtWidgets import (QApplication, QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QButtonGroup, QListWidget, QListWidgetItem, QFrame, QScrollArea, QWidget)

PREFS = os.path.expanduser("~/Library/Preferences/org.pouos.apparence.plist")
FONDS = "/usr/local/share/wallpapers"
DYN = "/usr/local/share/pou/fonds-dynamiques"

def _langue():
    try:
        v = open(os.path.expanduser("~/.config/pou/langue")).read().strip()
        if v:
            return v
    except OSError:
        pass
    x = os.environ.get("LANG", "fr")
    return "ptbr" if x.startswith("pt_BR") else x[:2]


l = _langue()
T = {
 "fr": dict(titre="Apparence", mode="Apparence", clair="Clair", sombre="Sombre", auto="Automatique",
            accent="Couleur d'accent", taille="Taille de l'affichage", grande="Grande", moyenne="Moyenne",
            petite="Petite", minimale="Minimale", fond="Fond d'écran", dyn="Dynamique : suit l'heure de la journée",
            note="La taille s'applique entièrement à la prochaine ouverture de session.", fermer="Fermer"),
 "ptbr": dict(titre="Aparência", mode="Aparência", clair="Claro", sombre="Escuro", auto="Automático",
            accent="Cor de destaque", taille="Tamanho da tela", grande="Grande", moyenne="Médio",
            petite="Pequeno", minimale="Mínimo", fond="Papel de parede", dyn="Dinâmico: acompanha a hora do dia",
            note="O tamanho é aplicado por completo na próxima sessão.", fermer="Fechar"),
 "en": dict(titre="Appearance", mode="Appearance", clair="Light", sombre="Dark", auto="Auto",
            accent="Accent color", taille="Display size", grande="Large", moyenne="Medium",
            petite="Small", minimale="Minimal", fond="Wallpaper", dyn="Dynamic: follows the time of day",
            note="The size is fully applied at your next login.", fermer="Close"),
}
T["pt"] = dict(T["ptbr"], mode="Aparência", clair="Claro", sombre="Escuro", taille="Tamanho do ecrã", moyenne="Médio",
               fond="Fundo de ecrã", note="O tamanho é aplicado por completo na próxima sessão.")
T["es"] = dict(titre="Apariencia", mode="Apariencia", clair="Claro", sombre="Oscuro", auto="Automático",
               accent="Color de énfasis", taille="Tamaño de pantalla", grande="Grande", moyenne="Mediano",
               petite="Pequeño", minimale="Mínimo", fond="Fondo de pantalla", dyn="Dinámico: sigue la hora del día",
               note="El tamaño se aplica por completo en el próximo inicio de sesión.", fermer="Cerrar")
T["it"] = dict(titre="Aspetto", mode="Aspetto", clair="Chiaro", sombre="Scuro", auto="Automatico",
               accent="Colore di risalto", taille="Dimensione dello schermo", grande="Grande", moyenne="Media",
               petite="Piccola", minimale="Minima", fond="Sfondo", dyn="Dinamico: segue l'ora del giorno",
               note="La dimensione si applica completamente alla prossima sessione.", fermer="Chiudi")
T["de"] = dict(titre="Erscheinungsbild", mode="Erscheinungsbild", clair="Hell", sombre="Dunkel", auto="Automatisch",
               accent="Akzentfarbe", taille="Anzeigegröße", grande="Groß", moyenne="Mittel",
               petite="Klein", minimale="Minimal", fond="Hintergrundbild", dyn="Dynamisch: folgt der Tageszeit",
               note="Die Größe wird vollständig bei der nächsten Anmeldung angewendet.", fermer="Schließen")
T["pl"] = dict(titre="Wygląd", mode="Wygląd", clair="Jasny", sombre="Ciemny", auto="Automatyczny",
               accent="Kolor akcentu", taille="Rozmiar ekranu", grande="Duży", moyenne="Średni",
               petite="Mały", minimale="Minimalny", fond="Tapeta", dyn="Dynamiczna: zależna od pory dnia",
               note="Rozmiar zostanie w pełni zastosowany przy następnym logowaniu.", fermer="Zamknij")
T["ja"] = dict(titre="外観", mode="外観", clair="ライト", sombre="ダーク", auto="自動",
               accent="アクセントカラー", taille="表示サイズ", grande="大", moyenne="中",
               petite="小", minimale="最小", fond="壁紙", dyn="ダイナミック:時間帯に合わせて変化",
               note="サイズは次回ログイン時に完全に反映されます。", fermer="閉じる")
L = T.get(l, T["en"])

# Noms des fonds d'écran : les fichiers portent des noms français ; on les traduit mot à mot.
# Ordre des langues : ptbr, pt, es, it, de, pl, ja, en
_ORD = ("ptbr", "pt", "es", "it", "de", "pl", "ja", "en")
MOTS_FONDS = {
 "Braise": ("Brasa", "Brasa", "Brasa", "Brace", "Glut", "Żar", "熾火", "Ember"),
 "Corail": ("Coral", "Coral", "Coral", "Corallo", "Koralle", "Koralowy", "コーラル", "Coral"),
 "Forêt": ("Floresta", "Floresta", "Bosque", "Foresta", "Wald", "Las", "森", "Forest"),
 "Glacier": ("Geleira", "Glaciar", "Glaciar", "Ghiacciaio", "Gletscher", "Lodowiec", "氷河", "Glacier"),
 "Indigo": ("Índigo", "Índigo", "Índigo", "Indaco", "Indigo", "Indygo", "インディゴ", "Indigo"),
 "Lagon": ("Lagoa", "Lagoa", "Laguna", "Laguna", "Lagune", "Laguna", "ラグーン", "Lagoon"),
 "Lavande": ("Lavanda", "Lavanda", "Lavanda", "Lavanda", "Lavendel", "Lawenda", "ラベンダー", "Lavender"),
 "Minuit": ("Meia-noite", "Meia-noite", "Medianoche", "Mezzanotte", "Mitternacht", "Północ", "真夜中", "Midnight"),
 "Prairie": ("Pradaria", "Pradaria", "Pradera", "Prateria", "Prärie", "Preria", "草原", "Prairie"),
 "Sable": ("Areia", "Areia", "Arena", "Sabbia", "Sand", "Piasek", "砂", "Sand"),
 "Aurore": ("Aurora", "Aurora", "Aurora", "Aurora", "Morgenrot", "Zorza", "暁", "Dawn"),
 "Brume": ("Neblina", "Neblina", "Niebla", "Foschia", "Dunst", "Mgła", "霞", "Mist"),
 "Lumière": ("Luz", "Luz", "Luz", "Luce", "Licht", "Światło", "光", "Light"),
 "Relief": ("Relevo", "Relevo", "Relieve", "Rilievo", "Relief", "Relief", "起伏", "Relief"),
 "Ruban": ("Fita", "Fita", "Cinta", "Nastro", "Band", "Wstęga", "リボン", "Ribbon"),
 "Verre": ("Vidro", "Vidro", "Vidrio", "Vetro", "Glas", "Szkło", "ガラス", "Glass"),
 "Archipel": ("Arquipélago", "Arquipélago", "Archipiélago", "Arcipelago", "Archipel", "Archipelag", "群島", "Archipelago"),
 "Canyon": ("Cânion", "Desfiladeiro", "Cañón", "Canyon", "Canyon", "Kanion", "渓谷", "Canyon"),
 "Collines": ("Colinas", "Colinas", "Colinas", "Colline", "Hügel", "Wzgórza", "丘陵", "Hills"),
 "Désert": ("Deserto", "Deserto", "Desierto", "Deserto", "Wüste", "Pustynia", "砂漠", "Desert"),
 "Lac": ("Lago", "Lago", "Lago", "Lago", "See", "Jezioro", "湖", "Lake"),
 "Littoral": ("Litoral", "Litoral", "Litoral", "Litorale", "Küste", "Wybrzeże", "海岸", "Coast"),
 "Montagnes": ("Montanhas", "Montanhas", "Montañas", "Montagne", "Berge", "Góry", "山々", "Mountains"),
 "Plateau": ("Planalto", "Planalto", "Meseta", "Altopiano", "Hochebene", "Płaskowyż", "高原", "Plateau"),
 "Toundra": ("Tundra", "Tundra", "Tundra", "Tundra", "Tundra", "Tundra", "ツンドラ", "Tundra"),
 "Volcan": ("Vulcão", "Vulcão", "Volcán", "Vulcano", "Vulkan", "Wulkan", "火山", "Volcano"),
 "(dynamique)": ("(dinâmico)", "(dinâmico)", "(dinámico)", "(dinamico)", "(dynamisch)", "(dynamiczne)", "(ダイナミック)", "(dynamic)"),
}


def nom_fond(nom):
    if l == "fr" or l not in _ORD:
        return nom
    i = _ORD.index(l)
    return " ".join(MOTS_FONDS[m][i] if m in MOTS_FONDS else m for m in nom.split())


# police (pt), curseur, barre du haut, Dock, ppp
TAILLES = {
    "grande":   dict(police=12, curseur=36, barre=32, dock=76, ppp=120, icones=64),
    "moyenne":  dict(police=10, curseur=24, barre=26, dock=60, ppp=96, icones=48),
    "petite":   dict(police=9, curseur=24, barre=22, dock=48, ppp=88, icones=32),
    "minimale": dict(police=8, curseur=24, barre=20, dock=38, ppp=80, icones=24),
}
ACCENTS = ["#5a64d8", "#2f8ce0", "#8e5bd8", "#d6488a", "#e5484d", "#e8892b", "#e6c229", "#30a46c", "#8b8d98"]


def prefs():
    try:
        with open(PREFS, "rb") as f:
            return plistlib.load(f)
    except (OSError, plistlib.InvalidFileException):
        return {"Mode": "clair", "Accent": ACCENTS[0], "Taille": "moyenne", "Fond": "", "Dynamique": "Montagnes"}


def sauver(**kw):
    p = prefs(); p.update(kw)
    os.makedirs(os.path.dirname(PREFS), exist_ok=True)
    with open(PREFS, "wb") as f:
        plistlib.dump(p, f)


def sh(*c):
    subprocess.run(c, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# Édition Légère (32 bits, Xfce) : mêmes réglages que l'édition Plasma (modèle 64 bits), appliqués par Xfce.
XFCE = not os.path.exists("/usr/local/bin/plasmashell")


def xq(canal, prop, typ, val):
    sh("xfconf-query", "-c", canal, "-p", prop, "-n", "-t", typ, "-s", str(val))


def xfce_proprietes(canal, fin):
    try:
        out = subprocess.run(["xfconf-query", "-c", canal, "-l"], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    return [l.strip() for l in out.splitlines() if l.strip().endswith(fin)]


ACCENT_DEBUT, ACCENT_FIN = "/* pouOS accent : début */", "/* pouOS accent : fin */"


def xfce_accent(c):
    """Couleur d'accent des applications GTK (sélections, cases, boutons principaux) : bloc pouOS dans gtk.css."""
    f = os.path.expanduser("~/.config/gtk-3.0/gtk.css")
    try:
        txt = open(f, encoding="utf-8").read()
    except OSError:
        txt = ""
    if ACCENT_DEBUT in txt and ACCENT_FIN in txt:
        txt = txt[:txt.index(ACCENT_DEBUT)] + txt[txt.index(ACCENT_FIN) + len(ACCENT_FIN):]
    bloc = (f"{ACCENT_DEBUT}\n@define-color theme_selected_bg_color {c};\n@define-color accent_bg_color {c};\n"
            f"*:selected, selection, row:selected, treeview.view:selected {{ background-color: {c}; color: #ffffff; }}\n"
            f"button.suggested-action, check:checked, radio:checked, switch:checked, progressbar progress, scale highlight "
            f"{{ background-color: {c}; border-color: {c}; }}\n{ACCENT_FIN}\n")
    try:
        os.makedirs(os.path.dirname(f), exist_ok=True)
        open(f, "w", encoding="utf-8").write(txt.rstrip() + ("\n" if txt.strip() else "") + bloc)
    except OSError:
        pass


def kw(fichier, groupe, cle, val):
    sh("kwriteconfig6", "--file", fichier, "--group", groupe, "--key", cle, str(val))


def plasma(js):
    sh("qdbus6", "org.kde.plasmashell", "/PlasmaShell", "org.kde.PlasmaShell.evaluateScript", js)


def gtk_sombre(sombre):
    """Applications GTK (Firefox, GIMP…) : préférence sombre dans GTK 3 et 4, relue en direct par les fenêtres ouvertes."""
    import configparser
    for v in ("gtk-3.0", "gtk-4.0"):
        f = os.path.expanduser("~/.config/%s/settings.ini" % v)
        c = configparser.RawConfigParser(); c.optionxform = str
        try:
            c.read(f, encoding="utf-8")
        except (OSError, configparser.Error):
            pass
        if not c.has_section("Settings"):
            c.add_section("Settings")
        c.set("Settings", "gtk-application-prefer-dark-theme", "1" if sombre else "0")
        try:
            os.makedirs(os.path.dirname(f), exist_ok=True)
            with open(f, "w", encoding="utf-8") as h:
                c.write(h, space_around_delimiters=False)
        except OSError:
            pass


def appliquer_mode(mode):
    if mode == "auto":
        h = datetime.datetime.now().hour
        mode = "clair" if 7 <= h < 19 else "sombre"
    sombre = mode == "sombre"
    if XFCE:
        xq("xsettings", "/Net/ThemeName", "string", "Adwaita-dark" if sombre else "Adwaita")
        gtk_sombre(sombre)
        return
    sh("plasma-apply-colorscheme", "BreezeDark" if sombre else "BreezeLight")
    gtk_sombre(sombre)
    sh("qdbus6", "org.kde.kded6", "/kded", "org.kde.kded6.loadModule", "gtkconfig")     # applications GTK (Firefox…) : thème en direct
    # L'icône du menu (pou-louse-symbolic) change de couleur toute seule avec le thème
    plasma('panels().forEach(function(p){p.widgets("org.kde.plasma.kickoff").forEach(function(w){'
           'w.currentConfigGroup=["General"];w.writeConfig("icon","pou-louse-symbolic");w.reloadConfig();});});')


def appliquer_accent(c):
    if XFCE:
        xfce_accent(c)
        return
    r, g, b = QColor(c).red(), QColor(c).green(), QColor(c).blue()
    kw("kdeglobals", "General", "AccentColor", f"{r},{g},{b}")
    kw("kdeglobals", "General", "accentColorFromWallpaper", "false")
    sh("plasma-apply-colorscheme", "--accent-color", c)


def appliquer_taille(nom):
    t = TAILLES[nom]
    if XFCE:
        xq("xsettings", "/Xft/DPI", "int", t["ppp"])
        xq("xsettings", "/Gtk/FontName", "string", f"Inter {t['police']}")
        xq("xsettings", "/Gtk/CursorThemeSize", "int", t["curseur"])
        xq("xfce4-panel", "/panels/panel-1/size", "uint", t["barre"])
        xq("xfce4-desktop", "/desktop-icons/icon-size", "uint", t["icones"])
        sh("gsettings", "set", "net.launchpad.plank.dock.settings:/net/launchpad/plank/docks/dock1/", "icon-size", str(t["dock"]))
        sauver(Taille=nom)
        return
    police = f"Inter,{t['police']},-1,5,400,0,0,0,0,0,0,0,0,0,0,1"
    for cle in ("font", "menuFont", "toolBarFont"):
        kw("kdeglobals", "General", cle, police)
    kw("kdeglobals", "General", "smallestReadableFont", f"Inter,{max(7, t['police'] - 2)},-1,5,400,0,0,0,0,0,0,0,0,0,0,1")
    kw("kdeglobals", "WM", "activeFont", f"Inter,{t['police']},-1,5,600,0,0,0,0,0,0,0,0,0,0,1")
    kw("kcmfonts", "General", "forceFontDPI", t["ppp"])
    kw("kcminputrc", "Mouse", "cursorSize", t["curseur"])
    kw("dolphinrc", "IconsMode", "IconSize", t["icones"])
    kw("kdeglobals", "KDE", "SingleClick", "false")
    try:
        subprocess.run(["xrdb", "-merge"], input=f"Xft.dpi: {t['ppp']}\nXcursor.size: {t['curseur']}\n",
                       text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        pass
    plasma('panels().forEach(function(p){ if (p.location == "top") p.height = %d; else p.height = %d; });'
           % (t["barre"], t["dock"]))
    plasma('desktops().forEach(function(d){ d.currentConfigGroup=["General"]; d.writeConfig("iconSize", %d); });'
           % {"grande": 4, "moyenne": 3, "petite": 2, "minimale": 1}[nom])
    sauver(Taille=nom)


def fond_fixe(chemin):
    if XFCE:
        props = xfce_proprietes("xfce4-desktop", "/last-image")
        if not props:
            try:
                ecrans = [l.split()[0] for l in subprocess.run(["xrandr"], capture_output=True, text=True, timeout=5).stdout.splitlines()
                          if " connected" in l]
            except (OSError, subprocess.TimeoutExpired):
                ecrans = []
            props = ["/backdrop/screen0/monitor%s/workspace0/last-image" % m for m in ecrans + ["0"]]
        for p in props:
            xq("xfce4-desktop", p, "string", chemin)
        return
    sh("plasma-apply-wallpaperimage", chemin)


def moment():
    h = datetime.datetime.now().hour + datetime.datetime.now().minute / 60
    if 5.5 <= h < 8: return "aube"
    if 8 <= h < 18: return "jour"
    if 18 <= h < 20.5: return "crepuscule"
    return "nuit"


def appliquer_dynamique(nom):
    f = os.path.join(DYN, nom, moment() + ".jpg")
    if os.path.exists(f):
        fond_fixe(f)


def service():
    """Fond dynamique + mode auto, vérifiés toutes les 10 minutes."""
    app = QApplication(sys.argv)
    app.setDesktopFileName("pou-apparence")
    app.setWindowIcon(QIcon("/usr/local/share/pou/pou-logo-couleur.png") if "pou-apparence" == "pou-apropos" else QIcon.fromTheme("pou-apparence", QIcon("/usr/local/share/pou/pou-logo-couleur.png"))); app.setQuitOnLastWindowClosed(False)
    etat = {"m": None}
    def tick():
        p = prefs()
        m = moment()
        if m != etat["m"]:
            etat["m"] = m
            if p.get("Dynamique"):
                appliquer_dynamique(p["Dynamique"])
            if p.get("Mode") == "auto":
                appliquer_mode("auto")
    # À l'ouverture de la session : on réapplique le thème choisi (il reste en place partout, même après un changement de langue)
    p0 = prefs()
    if os.path.exists(PREFS) and p0.get("Mode") in ("clair", "sombre", "auto"):
        appliquer_mode(p0["Mode"])
    tick()
    t = QTimer(); t.timeout.connect(tick); t.start(10 * 60 * 1000)
    # Une seule source de vérité : le thème actif de KDE. Le bouton « Mode sombre » du menu du haut (Luminosité et couleur),
    # Réglages du système et Réglages pouOS changent tous le même réglage ; ce suivi aligne les préférences pouOS (et GTK).
    def suivre():
        try:
            if XFCE:     # Xfce : thème GTK actif (Réglages Système, Apparence Xfce ou bouton du menu)
                c = subprocess.run(["xfconf-query", "-c", "xsettings", "-p", "/Net/ThemeName"],
                                   capture_output=True, text=True, timeout=5).stdout.strip().lower()
                c = "dark" if "dark" in c else "light"
            else:
                c = subprocess.run(["kreadconfig6", "--file", "kdeglobals", "--group", "General", "--key", "ColorScheme"],
                                   capture_output=True, text=True, timeout=5).stdout.strip().lower()
        except (OSError, subprocess.TimeoutExpired):
            return
        if "dark" not in c and "light" not in c:
            return
        m = "sombre" if "dark" in c else "clair"
        mode = prefs().get("Mode", "clair")
        if mode == "auto":
            mode = "clair" if 7 <= datetime.datetime.now().hour < 19 else "sombre"
        if m != mode:
            sauver(Mode=m)
            gtk_sombre(m == "sombre")
    ts = QTimer(); ts.timeout.connect(suivre); ts.start(10000 if XFCE else 3000)
    sys.exit(app.exec())


class Fenetre(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(L["titre"])
        ecran = QApplication.primaryScreen().availableGeometry()
        self.resize(min(760, ecran.width() - 40), min(640, ecran.height() - 40))
        p = prefs()
        v = QVBoxLayout(self); v.setSpacing(12)

        def titre(t):
            lb = QLabel(f"<b>{t}</b>"); v.addWidget(lb)

        def rangee(options, choix, rappel, icones=None):
            h = QHBoxLayout(); g = QButtonGroup(self); g.setExclusive(True)
            for i, (cle, texte) in enumerate(options):
                b = QPushButton(texte); b.setCheckable(True); b.setMinimumHeight(44)
                if icones:
                    b.setIcon(QIcon.fromTheme(icones[i])); b.setIconSize(QSize(24, 24))
                b.setChecked(cle == choix); b.clicked.connect(lambda _=False, c=cle: rappel(c))
                g.addButton(b); h.addWidget(b)
            v.addLayout(h)

        titre(L["mode"])
        rangee([("clair", L["clair"]), ("sombre", L["sombre"]), ("auto", L["auto"])], p.get("Mode", "clair"),
               lambda c: (sauver(Mode=c), appliquer_mode(c)), ["weather-clear", "weather-clear-night", "clock"])
        titre(L["accent"])
        h = QHBoxLayout()
        for c in ACCENTS:
            b = QPushButton(); b.setFixedSize(34, 34)
            b.setStyleSheet(f"background:{c}; border-radius:17px; border:2px solid {'#000' if c == p.get('Accent') else 'transparent'};")
            b.clicked.connect(lambda _=False, c=c: (sauver(Accent=c), appliquer_accent(c)))
            h.addWidget(b)
        h.addStretch(); v.addLayout(h)
        titre(L["taille"])
        rangee([(k, L[k]) for k in TAILLES], p.get("Taille", "moyenne"), appliquer_taille)
        n = QLabel(L["note"]); n.setStyleSheet("color: gray"); v.addWidget(n)
        titre(L["fond"])
        self.liste = QListWidget(); self.liste.setViewMode(QListWidget.ViewMode.IconMode)
        self.liste.setIconSize(QSize(176, 99)); self.liste.setGridSize(QSize(196, 140))
        self.liste.setResizeMode(QListWidget.ResizeMode.Adjust); self.liste.setMovement(QListWidget.Movement.Static)
        for d in sorted(glob.glob(FONDS + "/pouOS-*")):
            try:
                meta = json.load(open(d + "/metadata.json"))
            except (OSError, ValueError):
                continue
            nom = nom_fond(meta["KPlugin"]["Name"])
            it = QListWidgetItem(QIcon(QPixmap(d + "/contents/screenshot.jpg")), nom)
            img = (glob.glob(d + "/contents/images/*.jpg") or [""])[0]
            it.setData(Qt.ItemDataRole.UserRole, (img, meta.get("X-pouOS-Dynamique", "")))
            it.setToolTip(L["dyn"] if meta.get("X-pouOS-Dynamique") else nom)
            # les dynamiques en premier
            if meta.get("X-pouOS-Dynamique"):
                self.liste.insertItem(0, it)
            else:
                self.liste.addItem(it)
        self.liste.itemClicked.connect(self.choisir_fond)
        v.addWidget(self.liste, 1)
        b = QPushButton(L["fermer"]); b.clicked.connect(self.close); v.addWidget(b, 0, Qt.AlignmentFlag.AlignRight)

    def choisir_fond(self, it):
        img, dyn = it.data(Qt.ItemDataRole.UserRole)
        if dyn:
            sauver(Dynamique=dyn, Fond="")
            appliquer_dynamique(dyn)
        else:
            sauver(Dynamique="", Fond=img)
            fond_fixe(img)


if __name__ == "__main__":
    if "--dynamique" in sys.argv:
        service()
    elif "--taille" in sys.argv:
        appliquer_taille(sys.argv[sys.argv.index("--taille") + 1])
    else:
        app = QApplication(sys.argv)
        app.setDesktopFileName("pou-apparence")
        app.setWindowIcon(QIcon("/usr/local/share/pou/pou-logo-couleur.png") if "pou-apparence" == "pou-apropos" else QIcon.fromTheme("pou-apparence", QIcon("/usr/local/share/pou/pou-logo-couleur.png")))
        Fenetre().exec()
