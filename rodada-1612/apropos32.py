#!/usr/local/bin/python3.12
"""pouOS — « À propos de ce pouOS » : fenêtre d'informations comme « À propos de ce Mac ».

Vue d'ensemble (machine, système, Canivete, Eau, performance, lignée BSD), Stockage, Écrans, Assistance,
avec un raccourci vers Informations système (pou-materiel) qui lit et identifie tout le matériel.
"""
import json, os, re, subprocess, sys, time
sys.path.insert(0, "/usr/local/libexec")
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import (QApplication, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QProgressBar, QPushButton,
                             QTabWidget, QVBoxLayout, QWidget, QScrollArea)


def sh(*c):
    try:
        return subprocess.run(c, capture_output=True, text=True, timeout=6).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def langue():
    try:
        v = sh("kenv", "-q", "pou.lang")
        if v in ("fr", "ptbr", "pt", "es", "it", "de", "pl", "ja", "en"):
            return v
    except Exception:       # noqa: BLE001
        pass
    l = os.environ.get("LANG", "fr")
    return "ptbr" if l.startswith("pt_BR") else l[:2]


LNG = langue()
ORDRE = ["fr", "ptbr", "pt", "es", "it", "de", "pl", "ja", "en"]
# (clé: fr, ptbr, pt, es, it, de, pl, ja, en)
T = {
 "titre": ("À propos de ce pouOS", "Sobre este pouOS", "Acerca deste pouOS", "Acerca de este pouOS", "Informazioni su questo pouOS", "Über diesen pouOS", "Ten pouOS", "このpouOSについて", "About This pouOS"),
 "t_vue": ("Vue d'ensemble", "Visão geral", "Visão geral", "Resumen", "Panoramica", "Übersicht", "Przegląd", "概要", "Overview"),
 "t_stockage": ("Stockage", "Armazenamento", "Armazenamento", "Almacenamiento", "Archiviazione", "Speicher", "Pamięć masowa", "ストレージ", "Storage"),
 "t_ecrans": ("Écrans", "Telas", "Ecrãs", "Pantallas", "Schermi", "Displays", "Ekrany", "ディスプレイ", "Displays"),
 "t_assist": ("Assistance", "Suporte", "Assistência", "Soporte", "Assistenza", "Support", "Pomoc", "サポート", "Support"),
 "version": ("Version", "Versão", "Versão", "Versión", "Versione", "Version", "Wersja", "バージョン", "Version"),
 "ordi": ("Ordinateur", "Computador", "Computador", "Ordenador", "Computer", "Computer", "Komputer", "コンピュータ", "Computer"),
 "cpu": ("Processeur", "Processador", "Processador", "Procesador", "Processore", "Prozessor", "Procesor", "プロセッサ", "Processor"),
 "mem": ("Mémoire", "Memória", "Memória", "Memoria", "Memoria", "Speicher", "Pamięć", "メモリ", "Memory"),
 "gfx": ("Graphisme", "Gráficos", "Gráficos", "Gráficos", "Grafica", "Grafik", "Grafika", "グラフィックス", "Graphics"),
 "disque": ("Disque", "Disco", "Disco", "Disco", "Disco", "Festplatte", "Dysk", "ディスク", "Disk"),
 "noyau": ("Noyau", "Kernel", "Núcleo", "Núcleo", "Kernel", "Kernel", "Jądro", "カーネル", "Kernel"),
 "serie": ("Numéro de série", "Número de série", "Número de série", "Número de serie", "Numero di serie", "Seriennummer", "Numer seryjny", "シリアル番号", "Serial number"),
 "duree": ("Démarré depuis", "Ligado há", "Ligado há", "Encendido hace", "Acceso da", "Läuft seit", "Uruchomiony od", "稼働時間", "Up for"),
 "perf": ("Performance", "Desempenho", "Desempenho", "Rendimiento", "Prestazioni", "Leistung", "Wydajność", "パフォーマンス", "Performance"),
 "lignee": ("Lignée BSD", "Linhagem BSD", "Linhagem BSD", "Linaje BSD", "Discendenza BSD", "BSD-Herkunft", "Rodowód BSD", "BSDの系譜", "BSD lineage"),
 "rapport": ("Rapport système…", "Relatório do sistema…", "Relatório do sistema…", "Informe del sistema…", "Resoconto di sistema…", "Systembericht…", "Raport systemowy…", "システムレポート…", "System Report…"),
 "maj": ("Mise à jour de logiciels…", "Atualização de software…", "Atualização de software…", "Actualización de software…", "Aggiornamento software…", "Softwareaktualisierung …", "Aktualizacja oprogramowania…", "ソフトウェアアップデート…", "Software Update…"),
 "reglages": ("Réglages Système…", "Ajustes do Sistema…", "Definições do Sistema…", "Ajustes del Sistema…", "Impostazioni di Sistema…", "Systemeinstellungen …", "Ustawienia systemowe…", "システム設定…", "System Settings…"),
 "manuel": ("Manuel de l'utilisateur", "Manual do usuário", "Manual do utilizador", "Manual del usuario", "Manuale utente", "Benutzerhandbuch", "Podręcznik użytkownika", "ユーザーマニュアル", "User Guide"),
 "rapport_d": ("Identifie tout le matériel (processeur, graphisme, réseau, son, USB, stockage) et ses pilotes.", "Identifica todo o hardware (processador, gráficos, rede, áudio, USB, armazenamento) e seus drivers.", "Identifica todo o hardware (processador, gráficos, rede, áudio, USB, armazenamento) e os respetivos drivers.", "Identifica todo el hardware (procesador, gráficos, red, audio, USB, almacenamiento) y sus controladores.", "Identifica tutto l'hardware (processore, grafica, rete, audio, USB, archiviazione) e i suoi driver.", "Erkennt die gesamte Hardware (Prozessor, Grafik, Netzwerk, Audio, USB, Speicher) und ihre Treiber.", "Identyfikuje cały sprzęt (procesor, grafika, sieć, dźwięk, USB, pamięć) i jego sterowniki.", "すべてのハードウェア(プロセッサ、グラフィックス、ネットワーク、サウンド、USB、ストレージ)とドライバを識別します。", "Identifies all hardware (processor, graphics, network, audio, USB, storage) and its drivers."),
 "libres": ("libres sur", "livres de", "livres de", "libres de", "liberi su", "frei von", "wolne z", "空き /", "free of"),
 "aucun_ecran": ("Aucun écran détecté.", "Nenhuma tela detectada.", "Nenhum ecrã detetado.", "No se detectó ninguna pantalla.", "Nessuno schermo rilevato.", "Kein Display erkannt.", "Nie wykryto ekranu.", "ディスプレイが見つかりません。", "No display detected."),
 "live": ("Live (USB)", "Live (pendrive)", "Live (pen USB)", "Live (USB)", "Live (USB)", "Live (USB)", "Live (USB)", "ライブ(USB)", "Live (USB)"),
 "t_compat": ("Fonctions", "Recursos", "Recursos", "Funciones", "Funzioni", "Funktionen", "Funkcje", "機能", "Features"),
 "ouvrir_reglages": ("Ouvrir dans les Réglages", "Abrir nos Ajustes", "Abrir nas Definições", "Abrir en Ajustes", "Apri nelle Impostazioni", "In den Einstellungen öffnen", "Otwórz w Ustawieniach", "設定で開く", "Open in Settings"),
 "niv_logiciel": ("rendu logiciel", "renderização por software", "renderização por software", "renderizado por software", "rendering software", "Software-Rendering", "renderowanie programowe", "ソフトウェア描画", "software rendering"),
 "flacon_off": ("réserve inactive (Live sans stockage persistant)", "reserva inativa (Live sem armazenamento persistente)", "reserva inativa (Live sem armazenamento persistente)", "reserva inactiva (Live sin almacenamiento persistente)", "riserva inattiva (Live senza archivio persistente)", "Reserve inaktiv (Live ohne persistenten Speicher)", "rezerwa nieaktywna (Live bez trwałej pamięci)", "予備は無効(永続ストレージのない Live)", "reserve inactive (Live without persistent storage)"),
 "flacon_res": ("réservé", "reservado", "reservado", "reservado", "riservato", "reserviert", "zarezerwowano", "確保", "reserved"),
 "flacon_util": ("utilisé", "usado", "usado", "usado", "usato", "belegt", "użyto", "使用中", "used"),
 "profil": ("profil", "perfil", "perfil", "perfil", "profilo", "Profil", "profil", "プロファイル", "profile"),
 "mem_part": ("mémoire graphique partagée", "memória gráfica compartilhada", "memória gráfica partilhada", "memoria gráfica compartida", "memoria grafica condivisa", "gemeinsamer Grafikspeicher", "współdzielona pamięć graficzna", "共有グラフィックスメモリ", "shared graphics memory"),
 "mem_ded": ("mémoire graphique dédiée", "memória gráfica dedicada", "memória gráfica dedicada", "memoria gráfica dedicada", "memoria grafica dedicata", "dedizierter Grafikspeicher", "dedykowana pamięć graficzna", "専用グラフィックスメモリ", "dedicated graphics memory"),
 "mem_virt": ("graphisme virtuel", "gráficos virtuais", "gráficos virtuais", "gráficos virtuales", "grafica virtuale", "virtuelle Grafik", "wirtualna grafika", "仮想グラフィックス", "virtual graphics"),
 "couches": ("couches actives", "camadas ativas", "camadas ativas", "capas activas", "livelli attivi", "aktive Schichten", "aktywne warstwy", "有効な層", "active layers"),
 "prio": ("priorité : ", "prioridade: ", "prioridade: ", "prioridad: ", "priorità: ", "Priorität: ", "priorytet: ", "優先:", "priority: "),
}
FOCUS = {"repos": ("repos", "repouso", "repouso", "reposo", "riposo", "Ruhe", "spoczynek", "待機", "idle"),
         "usb": ("USB / SD", "USB / SD", "USB / SD", "USB / SD", "USB / SD", "USB / SD", "USB / SD", "USB / SD", "USB / SD"),
         "reseau": ("Internet", "Internet", "Internet", "Internet", "Internet", "Internet", "Internet", "インターネット", "Internet"),
         "disque": ("disque", "disco", "disco", "disco", "disco", "Festplatte", "dysk", "ディスク", "disk"),
         "calcul": ("calcul", "cálculo", "cálculo", "cálculo", "calcolo", "Rechnen", "obliczenia", "計算", "compute")}


def t(c):
    i = ORDRE.index(LNG) if LNG in ORDRE else 8
    return T[c][i]


def lignee():
    try:
        d = json.load(open("/usr/local/share/pou/lignee.json"))
        return d["court"].get(LNG, d["court"]["en"])
    except (OSError, ValueError, KeyError):
        return "FreeBSD · OpenBSD · NetBSD · 4.4BSD-Lite · NeXTSTEP / Rhapsody / Darwin"


def release():
    rel = {}
    try:
        for l in open("/usr/local/etc/pou-release"):
            if "=" in l:
                k, v = l.strip().split("=", 1); rel[k] = v.strip('"')
    except OSError:
        pass
    return rel


def gpu_nom():
    gpu, cur, fab = "", None, ""
    for l in sh("pciconf", "-lv").splitlines():
        if not l.startswith(" "):
            cur = "display" if "class=0x03" in l else None
            fab = ""
        elif cur:
            if l.strip().startswith("vendor"):
                fab = l.split("=", 1)[1].strip().strip("'")
            elif l.strip().startswith("device"):
                gpu = (fab + " " + l.split("=", 1)[1].strip().strip("'")).strip(); break
    return gpu or fab


def duree():
    m = re.search(r"sec = (\d+)", sh("sysctl", "-n", "kern.boottime"))
    if not m:
        return "—"
    s = int(time.time()) - int(m.group(1))
    j, r = divmod(s, 86400); h, r = divmod(r, 3600)
    return ("%d j " % j if j else "") + "%d h %02d min" % (h, r // 60)


# ----------------------------------------------------------------------------- miniatures (icônes vectorielles propres à pouOS)
COULEURS = {
    "version": ("#5a64d8", "#8a7bf0"), "ordi": ("#5AC8FA", "#007AFF"), "serie": ("#8E8E93", "#636366"), "cpu": ("#FF9F0A", "#FF6A00"),
    "mem": ("#34C759", "#30A14E"), "gfx": ("#AF52DE", "#7D3CC9"), "disque": ("#64D2FF", "#0A84FF"), "noyau": ("#8E8E93", "#48484A"),
    "perf": ("#FF453A", "#D70015"), "lignee": ("#A2845E", "#7B5E3A"), "duree": ("#5E5CE6", "#3634A3"),
    "eau": ("#FF6AC1", "#8E4DFF"), "canivete": ("#FF9F0A", "#FF375F"), "freebsd": ("#E5484D", "#9B1C2C"), "bsd44": ("#A2845E", "#6E4B2A"),
    "openbsd": ("#FFD60A", "#E0A100"), "netbsd": ("#FF8A3D", "#E8590C"), "nextstep": ("#3A3A3C", "#000000"), "mach": ("#8E8E93", "#3A3A3C"),
    "rhapsody": ("#FF6482", "#C2185B"), "darwin": ("#30D158", "#0A7F3A"),
}


def tuile(cle, taille=56, gris=False):
    """Tuile arrondie (dégradé) avec un pictogramme blanc dessiné en vecteur."""
    if cle in ("canivete", "eau", "crossfade", "flacon"):          # icônes SVG officielles des quatre recettes pouOS
        try:
            from PyQt6.QtSvg import QSvgRenderer
            pm = QPixmap(taille * 2, taille * 2); pm.fill(Qt.GlobalColor.transparent)
            q = QPainter(pm); q.setRenderHint(QPainter.RenderHint.Antialiasing)
            ok = QSvgRenderer("/usr/local/share/icons/hicolor/scalable/apps/pou-%s.svg" % cle).render(q, QRectF(0, 0, taille * 2, taille * 2)); q.end()
            pm.setDevicePixelRatio(2.0)
            return pm
        except Exception:
            pass
    pm = QPixmap(taille * 2, taille * 2); pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm); p.setRenderHint(QPainter.RenderHint.Antialiasing); p.scale(taille * 2 / 100.0, taille * 2 / 100.0)
    c1, c2 = COULEURS.get(cle, ("#8E8E93", "#636366"))
    if gris:
        c1, c2 = "#B0B0B5", "#8E8E93"
    g = QLinearGradient(0, 0, 0, 100); g.setColorAt(0, QColor(c1)); g.setColorAt(1, QColor(c2))
    p.setBrush(QBrush(g)); p.setPen(Qt.PenStyle.NoPen); p.drawRoundedRect(QRectF(2, 2, 96, 96), 22, 22)
    st = QPen(QColor("white"), 5.5); st.setCapStyle(Qt.PenCapStyle.RoundCap); st.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(st); p.setBrush(Qt.BrushStyle.NoBrush)
    blanc = QBrush(QColor("white")); R = QRectF; P = QPointF
    L = lambda a, b, c, d: p.drawLine(P(a, b), P(c, d))
    if cle == "ordi":
        p.drawRoundedRect(R(20, 24, 60, 40), 6, 6); L(50, 64, 50, 76); L(34, 77, 66, 77)
    elif cle == "cpu":
        p.drawRoundedRect(R(30, 30, 40, 40), 6, 6); p.setBrush(blanc); p.drawRect(R(42, 42, 16, 16)); p.setBrush(Qt.BrushStyle.NoBrush)
        for k in (38, 50, 62):
            L(k, 18, k, 30); L(k, 70, k, 82); L(18, k, 30, k); L(70, k, 82, k)
    elif cle == "mem":
        p.drawRoundedRect(R(14, 34, 72, 30), 5, 5)
        p.setBrush(blanc)
        for k in range(4):
            p.drawRect(R(24 + k * 15, 42, 8, 14))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for k in range(5):
            L(22 + k * 14, 64, 22 + k * 14, 72)
    elif cle == "gfx":
        p.drawRoundedRect(R(14, 30, 72, 38), 6, 6); p.drawEllipse(P(40, 49), 11, 11); L(40, 38, 40, 60); L(29, 49, 51, 49); L(66, 40, 78, 40); L(66, 58, 78, 58)
    elif cle == "disque":
        p.drawEllipse(R(24, 20, 52, 20)); L(24, 30, 24, 70); L(76, 30, 76, 70); p.drawArc(R(24, 60, 52, 20), 180 * 16, 180 * 16); p.drawArc(R(24, 40, 52, 20), 180 * 16, 180 * 16)
    elif cle in ("noyau", "mach"):
        if cle == "noyau":
            p.drawEllipse(P(50, 50), 14, 14)
            import math
            for k in range(8):
                a = k * math.pi / 4; L(50 + 22 * math.cos(a), 50 + 22 * math.sin(a), 50 + 31 * math.cos(a), 50 + 31 * math.sin(a))
        else:
            p.setPen(QPen(QColor("white"), 5.5, Qt.PenStyle.DashLine)); p.drawRoundedRect(R(22, 22, 56, 56), 8, 8)
            p.setPen(st); p.setBrush(blanc); p.drawRoundedRect(R(42, 42, 16, 16), 3, 3)
    elif cle == "perf":
        p.drawArc(R(18, 24, 64, 64), 20 * 16, 140 * 16); L(50, 56, 66, 38); p.setBrush(blanc); p.drawEllipse(P(50, 56), 5, 5)
    elif cle == "lignee" or cle == "bsd44":
        L(50, 80, 50, 50); L(50, 62, 32, 44); L(50, 62, 68, 40); L(50, 50, 50, 24); p.setBrush(blanc)
        for (x, y) in ((32, 42), (68, 38), (50, 22)):
            p.drawEllipse(P(x, y), 5, 5)
    elif cle == "duree":
        p.drawEllipse(P(50, 50), 28, 28); L(50, 50, 50, 32); L(50, 50, 64, 56)
    elif cle == "serie":
        for k, w in enumerate((3, 6, 3, 8, 3, 5, 3, 7)):
            p.setPen(QPen(QColor("white"), w)); x = 24 + k * 7; L(x, 30, x, 70)
    elif cle in ("version", "freebsd"):
        for k in range(3):
            p.drawRoundedRect(R(20 + k * 4, 24 + k * 19, 60 - k * 8, 14), 5, 5)
    elif cle == "eau":
        d = QPainterPath(); d.moveTo(50, 16); d.lineTo(82, 50); d.lineTo(50, 84); d.lineTo(18, 50); d.closeSubpath(); p.drawPath(d)
        L(18, 50, 82, 50); L(50, 16, 38, 50); L(50, 16, 62, 50); L(38, 50, 50, 84); L(62, 50, 50, 84)
    elif cle == "canivete":
        import math
        for k in range(6):
            a = k * math.pi / 3; p.drawEllipse(P(50 + 15 * math.cos(a), 50 + 15 * math.sin(a)), 15, 15)
    elif cle == "openbsd":
        d = QPainterPath(); d.moveTo(50, 16); d.lineTo(78, 26); d.lineTo(76, 54); d.quadTo(70, 76, 50, 86); d.quadTo(30, 76, 24, 54); d.lineTo(22, 26); d.closeSubpath(); p.drawPath(d); L(40, 50, 47, 58); L(47, 58, 62, 40)
    elif cle == "netbsd":
        p.drawEllipse(P(50, 50), 30, 30); p.drawEllipse(R(36, 20, 28, 60)); L(20, 50, 80, 50)
    elif cle == "nextstep":
        d = QPainterPath(); d.moveTo(50, 16); d.lineTo(80, 33); d.lineTo(80, 67); d.lineTo(50, 84); d.lineTo(20, 67); d.lineTo(20, 33); d.closeSubpath(); p.drawPath(d)
        L(50, 50, 50, 84); L(50, 50, 20, 33); L(50, 50, 80, 33)
    elif cle == "rhapsody":
        p.drawRoundedRect(R(16, 22, 44, 34), 6, 6); p.drawRoundedRect(R(40, 44, 44, 34), 6, 6)
    elif cle == "darwin":
        d = QPainterPath(); d.moveTo(28, 16); d.lineTo(58, 16); d.lineTo(74, 32); d.lineTo(74, 84); d.lineTo(28, 84); d.closeSubpath(); p.drawPath(d)
        L(58, 16, 58, 32); L(58, 32, 74, 32); L(38, 50, 64, 50); L(38, 62, 64, 62); L(38, 74, 54, 74)
    p.end()
    pm.setDevicePixelRatio(2.0)
    return pm


STATUT_COUL = {"integre": "#34C759", "partiel": "#FF9500", "inspiration": "#5E5CE6", "non": "#8E8E93"}
CARTE_QSS = "QFrame#carte { border: 1px solid rgba(128,128,128,0.32); border-radius: 12px; background: rgba(128,128,128,0.07); }"


def charger_json(chemin):
    try:
        return json.load(open(chemin))
    except (OSError, ValueError):
        return {}


def etat_couches():
    try:
        return json.loads(sh("/usr/local/bin/pou-couches", "etat") or "{}")
    except ValueError:
        return {}


def ligne_metal(et):
    m = et.get("eau", et)
    if not m:
        return ""
    niv = {"vulkan": "Vulkan", "opengl": "OpenGL", "logiciel": t("niv_logiciel")}.get(m.get("niveau", ""), "")
    parts = [niv] if niv else []
    if m.get("gpus"):
        parts.append(m["gpus"][0]["nom"])
    mem = m.get("memoire") or {}
    ty = {"integree": "mem_part", "dediee": "mem_ded", "virtuelle": "mem_virt"}.get(mem.get("type", ""))
    if ty:
        parts.append("%s %s" % (t(ty), ("%d %%" % mem["reserve_pct"]) if mem.get("reserve_pct") is not None else ""))
    if m.get("profil"):
        parts.append("%s : %s" % (t("profil"), m["profil"]))
    if m.get("vaapi"):
        parts.append("VA-API : " + ", ".join(m["vaapi"]))
    return " · ".join(x.strip() for x in parts if x.strip())


def ligne_canivete(et):
    r = et.get("canivete", et)
    if not r:
        return ""
    ok = lambda b: "✓" if b else "—"
    txt = "FreeBSD ✓ · Linux %s · Windows (Wine) %s" % (ok(r.get("linux")), ok(r.get("windows")))
    if r.get("prefixes"):
        txt += " (%d)" % r["prefixes"]
    return txt


def ligne_flacon(et):
    f = et.get("flacon") or {}
    if not f:
        return ""
    if not f.get("actif"):
        return t("flacon_off")
    txt = "%s : %d Mo · %s : %d Mo" % (t("flacon_res"), f["reserve_mo"], t("flacon_util"), f["utilise_mo"])
    if f.get("compression"):
        txt += " · lz4 ×%.2f" % f["compression"]
    return txt


def carte(cle, titre, statut_txt, statut_cle, papel, ajoute, limite, labels, actuel="", gris=False):
    f = QFrame(); f.setObjectName("carte"); f.setStyleSheet(CARTE_QSS)
    h = QHBoxLayout(f); h.setContentsMargins(14, 12, 14, 12); h.setSpacing(14)
    im = QLabel(); im.setPixmap(tuile(cle, 64, gris)); im.setFixedSize(64, 64); im.setAlignment(Qt.AlignmentFlag.AlignTop); h.addWidget(im, 0, Qt.AlignmentFlag.AlignTop)
    col = QVBoxLayout(); col.setSpacing(5)
    ligne = QHBoxLayout(); ligne.setSpacing(8)
    a = QLabel("<b style='font-size:15px'>%s</b>" % titre); ligne.addWidget(a)
    b = QLabel(statut_txt); b.setStyleSheet("color:white; background:%s; border-radius:8px; padding:1px 8px; font-size:11px; font-weight:600" % STATUT_COUL.get(statut_cle, "#8E8E93"))
    ligne.addWidget(b); ligne.addStretch(); col.addLayout(ligne)
    d = QLabel(papel); d.setWordWrap(True); col.addWidget(d)
    if actuel:
        c = QLabel("<b>%s :</b> %s" % (labels["actuel"], actuel)); c.setWordWrap(True); c.setStyleSheet("color:#2c7be5"); c.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse); col.addWidget(c)
    ta = QLabel("<b>%s</b>" % labels["ajoute"]); col.addWidget(ta)
    for x in ajoute:
        li = QLabel("•  " + x); li.setWordWrap(True); li.setContentsMargins(6, 0, 0, 0); col.addWidget(li)
    lm = QLabel("<i><b>%s :</b> %s</i>" % (labels["limite"], limite)); lm.setWordWrap(True); lm.setStyleSheet("color: gray"); col.addWidget(lm)
    h.addLayout(col, 1)
    return f


def page_cartes(ids):
    data = charger_json("/usr/local/share/pou/crossfade.json")
    lig = charger_json("/usr/local/share/pou/lignee.json")
    if not data:
        return QLabel("—")
    lg = LNG if LNG in ORDRE else "en"
    labels = {k: v.get(lg, v.get("en", "")) for k, v in data["labels"].items()}
    statuts = lig.get("statuts", {})
    et = etat_couches() if any(i in ("eau", "canivete", "flacon") for i in ids) else {}
    w = QWidget(); v = QVBoxLayout(w); v.setContentsMargins(14, 12, 14, 12); v.setSpacing(10)
    intro = QLabel(labels["intro"]); intro.setWordWrap(True); intro.setStyleSheet("color: gray"); v.addWidget(intro)
    for en in data["entrees"]:
        if en["id"] not in ids:
            continue
        tr = en["t"].get(lg, en["t"]["en"])
        actuel = ligne_metal(et) if en["id"] == "eau" else ligne_canivete(et) if en["id"] == "canivete" else ligne_flacon(et) if en["id"] == "flacon" else ""
        st = statuts.get(en["statut"], {}).get(lg, en["statut"])
        v.addWidget(carte(en["id"], en["nom"], st, en["statut"], tr["papel"], tr["ajoute"], tr["limite"], labels, actuel, gris=en["statut"] == "non"))
    v.addStretch(1)
    sc = QScrollArea(); sc.setWidgetResizable(True); sc.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff); sc.setWidget(w); sc.setFrameShape(QScrollArea.Shape.NoFrame)
    return sc


def ligne_gouverneur():
    try:
        e = json.load(open("/var/run/pou-gouverneur.json"))
        if time.time() - e.get("horodatage", 0) < 20:
            f = FOCUS.get(e["focus"], (e["focus"],) * 9)[ORDRE.index(LNG) if LNG in ORDRE else 8]
            return "%s%s · CPU %.0f %%" % (t("prio"), f, e["cpu"])
    except (OSError, ValueError, KeyError):
        pass
    return ""


def page_recursos():
    """Les cinq recettes (Gouverneur, Canivete, Eau, Flacon, Crossfade) : même fiche, même importance."""
    import pou_recursos as pr
    et = etat_couches()
    actuel = {"gouverneur": ligne_gouverneur(), "eau": ligne_metal(et), "canivete": ligne_canivete(et), "flacon": ligne_flacon(et), "crossfade": ""}
    w = QWidget(); v = QVBoxLayout(w); v.setContentsMargins(14, 12, 14, 12); v.setSpacing(14)
    lg = LNG if LNG in ORDRE else "en"
    for cle in pr.ORDRE:
        v.addWidget(pr.fiche(cle, lg, actuel.get(cle, ""), (t("ouvrir_reglages"), lambda _=False: lancer(["/usr/local/bin/pou-reglages", "couches"]))))
    v.addStretch(1)
    sc = QScrollArea(); sc.setWidgetResizable(True); sc.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff); sc.setWidget(w); sc.setFrameShape(QScrollArea.Shape.NoFrame)
    return sc


# ----------------------------------------------------------------------------- vue d'ensemble
def vue():
    rel = release()
    fab = sh("kenv", "-q", "smbios.system.maker"); mod = sh("kenv", "-q", "smbios.system.product")
    vide = ("To be filled", "Default string", "System Product Name", "O.E.M.")
    machine = " ".join(x for x in (fab, mod) if x and not any(v in x for v in vide)) or sh("hostname")
    cpu = re.sub(r"\s+", " ", sh("sysctl", "-n", "hw.model")); ncpu = sh("sysctl", "-n", "hw.ncpu")
    mem = int(sh("sysctl", "-n", "hw.physmem") or 0) / 1024 ** 3
    df = sh("df", "-k", "/").splitlines()
    if os.path.exists("/etc/diskless"):
        disque = t("live")
    elif len(df) > 1:
        p = df[1].split(); disque = "%.0f Go %s %.0f Go" % (int(p[3]) / 1024 ** 2, t("libres"), int(p[1]) / 1024 ** 2)
    else:
        disque = "—"
    serie = sh("kenv", "-q", "smbios.system.serial")
    et = etat_couches()
    perf = "—"
    try:
        e = json.load(open("/var/run/pou-gouverneur.json"))
        if time.time() - e.get("horodatage", 0) < 20:
            f = FOCUS.get(e["focus"], (e["focus"],) * 9)[ORDRE.index(LNG) if LNG in ORDRE else 8]
            perf = "%s%s · CPU %.0f %%" % (t("prio"), f, e["cpu"])
    except (OSError, ValueError, KeyError):
        pass
    rows = [("version", t("version"), "pouOS %s · FreeBSD %s" % (rel.get("VERSION", "0.1"), sh("uname", "-r").split("-")[0])),
            ("ordi", t("ordi"), machine), ("cpu", t("cpu"), "%s (× %s)" % (cpu, ncpu) if ncpu else cpu), ("mem", t("mem"), "%.0f Go" % mem),
            ("gfx", t("gfx"), gpu_nom() or "—"), ("eau", "Eau", ligne_metal(et) or "—"), ("canivete", "Canivete", ligne_canivete(et) or "—"),
            ("disque", t("disque"), disque), ("noyau", t("noyau"), sh("uname", "-sr")), ("perf", t("perf"), perf), ("lignee", t("lignee"), lignee())]
    if serie and not any(v in serie for v in vide):
        rows.insert(2, ("serie", t("serie"), serie))
    rows.append(("duree", t("duree"), duree()))
    return rows, machine


def onglet_vue(rows):
    w = QWidget(); v = QVBoxLayout(w); v.setContentsMargins(14, 12, 14, 12); v.setSpacing(8)
    for cle, k, val in rows:
        f = QFrame(); f.setObjectName("carte"); f.setStyleSheet(CARTE_QSS)
        h = QHBoxLayout(f); h.setContentsMargins(12, 8, 12, 8); h.setSpacing(12)
        im = QLabel(); im.setPixmap(tuile(cle, 40)); im.setFixedSize(40, 40); h.addWidget(im)
        col = QVBoxLayout(); col.setSpacing(0)
        a = QLabel(k); a.setStyleSheet("color: gray; font-size: 11px"); col.addWidget(a)
        b = QLabel(val); b.setWordWrap(True); b.setStyleSheet("font-weight:600"); b.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse); col.addWidget(b)
        h.addLayout(col, 1); v.addWidget(f)
    v.addStretch(1)
    sc = QScrollArea(); sc.setWidgetResizable(True); sc.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff); sc.setWidget(w); sc.setFrameShape(QScrollArea.Shape.NoFrame)
    return sc


def onglet_stockage():
    w = QWidget(); v = QVBoxLayout(w); v.setContentsMargins(18, 14, 18, 8)
    n = 0
    for l in sh("df", "-kT").splitlines()[1:]:
        p = l.split()
        if len(p) < 7 or p[1] in ("devfs", "tmpfs", "fdescfs", "linprocfs", "linsysfs", "nullfs", "procfs", "unionfs") or p[6].startswith(("/compat", "/dev", "/var/run")):
            continue
        tot, used = int(p[2]) * 1024, int(p[3]) * 1024
        if tot <= 0:
            continue
        n += 1
        ligne = QHBoxLayout(); im = QLabel(); im.setPixmap(tuile("disque", 36)); im.setFixedSize(36, 36); ligne.addWidget(im)
        col = QVBoxLayout(); col.setSpacing(2)
        col.addWidget(QLabel("<b>%s</b> — %s · %s" % (p[6], p[0], p[1])))
        barre = QProgressBar(); barre.setRange(0, 1000); barre.setValue(int(1000 * used / tot)); barre.setTextVisible(False); barre.setFixedHeight(10); col.addWidget(barre)
        info = QLabel("%.1f Go / %.1f Go" % (used / 1024 ** 3, tot / 1024 ** 3)); info.setStyleSheet("color: gray"); col.addWidget(info)
        ligne.addLayout(col, 1); v.addLayout(ligne)
    if not n:
        v.addWidget(QLabel("—"))
    v.addStretch(1)
    return w


def onglet_ecrans():
    w = QWidget(); v = QVBoxLayout(w); v.setContentsMargins(18, 14, 18, 8)
    n = 0
    for l in sh("xrandr", "--query").splitlines():
        m = re.match(r"(\S+) connected (primary )?(\d+x\d+)", l)
        if m:
            n += 1
            ligne = QHBoxLayout(); im = QLabel(); im.setPixmap(tuile("ordi", 36)); im.setFixedSize(36, 36); ligne.addWidget(im)
            ligne.addWidget(QLabel("<b>%s</b> — %s" % (m.group(1), m.group(3))), 1); v.addLayout(ligne)
    if not n:
        v.addWidget(QLabel(t("aucun_ecran")))
    v.addStretch(1)
    return w


def lancer(cmd):
    try:
        subprocess.Popen(cmd, start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass


def onglet_assistance():
    w = QWidget(); v = QVBoxLayout(w); v.setContentsMargins(18, 14, 18, 8)
    d = QLabel(t("rapport_d")); d.setWordWrap(True); d.setStyleSheet("color: gray"); v.addWidget(d)
    for cle, cmd, principal in (("rapport", ["/usr/local/bin/pou-materiel"], True), ("maj", ["/usr/local/bin/pou-boutique", "--maj"], False),
                                ("reglages", ["/usr/local/bin/pou-reglages"], False), ("manuel", ["xdg-open", "/usr/local/share/pou/manuel/index.html"], False)):
        b = QPushButton(t(cle)); b.clicked.connect(lambda _=False, c=cmd: lancer(c))
        if principal:
            b.setDefault(True)
        v.addWidget(b)
    v.addStretch(1)
    return w


def construire():
    app = QApplication.instance() or QApplication(sys.argv)
    app.setDesktopFileName("pou-apropos")
    app.setWindowIcon(QIcon("/usr/local/share/pou/pou-logo-couleur.png"))
    dlg = QDialog(); dlg.setWindowTitle(t("titre")); dlg.resize(*(lambda _g: (min(780, _g.width() - 16), min(720, _g.height() - 40)))(__import__("PyQt6.QtWidgets", fromlist=["QApplication"]).QApplication.primaryScreen().availableGeometry())); dlg.setMinimumSize(*(lambda _g: (min(600, _g.width() - 16), min(440, _g.height() - 40)))(__import__("PyQt6.QtWidgets", fromlist=["QApplication"]).QApplication.primaryScreen().availableGeometry()))
    v = QVBoxLayout(dlg); v.setContentsMargins(20, 16, 20, 14); v.setSpacing(8)
    rows, machine = vue()
    tete = QHBoxLayout(); tete.setSpacing(16)
    logo = QLabel(); pm = QPixmap("/usr/local/share/pou/pou-logo-couleur.png")
    if not pm.isNull():
        logo.setPixmap(pm.scaledToHeight(76, Qt.TransformationMode.SmoothTransformation))
    tete.addWidget(logo)
    col = QVBoxLayout(); col.setSpacing(0)
    titre = QLabel("<span style='font-weight:700'>pou</span><span style='font-weight:700;color:#5a64d8'>OS</span>"); f = QFont(); f.setPointSize(26); titre.setFont(f); col.addWidget(titre)
    sous = QLabel(rows[0][2]); sous.setStyleSheet("color: gray"); col.addWidget(sous)
    sous2 = QLabel(machine); sous2.setStyleSheet("font-weight:600"); col.addWidget(sous2)
    tete.addLayout(col, 1); v.addLayout(tete)
    tabs = QTabWidget()
    tabs.addTab(onglet_vue(rows), t("t_vue"))
    tabs.addTab(page_recursos(), t("t_compat"))
    tabs.addTab(page_cartes(("freebsd", "bsd44", "openbsd", "netbsd", "nextstep", "mach", "rhapsody", "darwin")), t("lignee"))
    tabs.addTab(onglet_stockage(), t("t_stockage")); tabs.addTab(onglet_ecrans(), t("t_ecrans")); tabs.addTab(onglet_assistance(), t("t_assist"))
    v.addWidget(tabs, 1)
    h = QHBoxLayout(); h.addStretch()
    r = QPushButton(t("rapport")); r.setDefault(True); r.clicked.connect(lambda: lancer(["/usr/local/bin/pou-materiel"]))
    h.addWidget(r); h.addStretch(); v.addLayout(h)
    return dlg, tabs


if __name__ == "__main__":
    app = QApplication(sys.argv)
    dlg, _ = construire()
    dlg.exec()
