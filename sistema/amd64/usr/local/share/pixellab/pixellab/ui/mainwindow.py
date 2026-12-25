"""Janela principal: barra de modos, menus contextuais, status e notificações."""
import os

from PyQt5.QtCore import Qt, QSettings, QTimer, QSize, QPropertyAnimation, QPoint
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import (QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QToolButton, QStackedWidget,
                             QButtonGroup, QFrame, QLabel, QAction, QMessageBox, QProgressBar, QApplication,
                             QMenu, QGraphicsOpacityEffect)

from .. import __version__, APP_NAME
from . import theme


class Toast(QLabel):
    def __init__(self, parent):
        super().__init__(parent)
        self.setStyleSheet("background: rgba(20,20,26,225); color: white; border-radius: 10px; padding: 10px 18px;")
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.hide()
        self._t = QTimer(self)
        self._t.setSingleShot(True)
        self._t.timeout.connect(self.hide)

    def show_text(self, text, ms=2200):
        self.setText(text)
        self.adjustSize()
        p = self.parentWidget()
        self.move((p.width() - self.width()) // 2, p.height() - self.height() - 48)
        self.raise_()
        self.show()
        self._t.start(ms)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.settings = QSettings("PixelLab", "PixelLab")
        theme.apply_theme(QApplication.instance(), self.settings.value("theme", "dark"))
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(theme.app_icon())
        self.resize(1440, 900)
        self.setMinimumSize(800, 560)
        self.llm = None

        from .home import HomeMode
        from .editor import EditorMode
        from .photos import PhotosMode
        from .board import BoardMode
        from .create import CreateMode

        root = QWidget()
        rl = QHBoxLayout(root)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(0)
        bar = QFrame()
        bar.setObjectName("ModeBar")
        bar.setFixedWidth(84)
        bl = QVBoxLayout(bar)
        bl.setContentsMargins(0, 10, 0, 10)
        bl.setSpacing(2)
        self.stack = QStackedWidget()
        self.mode_group = QButtonGroup(self)
        self.modes = {}
        self.mode_buttons = {}

        self.home = HomeMode(self)
        self.editor = EditorMode(self)
        self.photos = PhotosMode(self)
        self.board = BoardMode(self)
        self.create = CreateMode(self)
        entries = [("home", "home", "Início", self.home), ("editor", "editor", "Editor", self.editor),
                   ("photos", "photos", "Fotos", self.photos), ("board", "board", "Quadro", self.board),
                   ("create", "create", "Criar", self.create)]
        for i, (mid, ic, label, w) in enumerate(entries):
            b = QToolButton()
            b.setIcon(theme.icon(ic, 26))
            b.setIconSize(QSize(26, 26))
            b.setText(label)
            b.setToolTip("%s  (Alt+%d)" % (label, i + 1))
            b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            b.setCheckable(True)
            b.setFixedSize(72, 62)
            b.clicked.connect(lambda _=False, m=mid: self.switch_mode(m))
            self.mode_group.addButton(b)
            bl.addWidget(b, 0, Qt.AlignHCenter)
            self.modes[mid] = w
            self.mode_buttons[mid] = b
            self.stack.addWidget(w)
            a = QAction(self)
            a.setShortcut(QKeySequence("Alt+%d" % (i + 1)))
            a.setShortcutContext(Qt.ApplicationShortcut)
            a.triggered.connect(lambda _=False, m=mid: self.switch_mode(m))
            self.addAction(a)
        bl.addStretch(1)
        self.extra_buttons = []
        for ic, label, tip, fn in (("magic", "Assistir", "Assistente — peça em linguagem natural (Ctrl+K)", self.show_assistant),
                                   ("settings", "Ajustes", "Preferências (Ctrl+,)", self.show_prefs),
                                   ("theme", "Tema", "Alternar tema claro/escuro", self.toggle_theme)):
            b = QToolButton()
            b.setIcon(theme.icon(ic, 22))
            b.setText(label)
            b.setToolTip(tip)
            b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            b.setFixedSize(72, 52)
            b.clicked.connect(fn)
            bl.addWidget(b, 0, Qt.AlignHCenter)
            self.extra_buttons.append(b)
        self.mode_bar = bar
        for seq, fn in (("Ctrl+K", self.show_assistant), ("Ctrl+,", self.show_prefs)):
            a = QAction(self)
            a.setShortcut(QKeySequence(seq))
            a.setShortcutContext(Qt.ApplicationShortcut)
            a.triggered.connect(fn)
            self.addAction(a)
        rl.addWidget(bar)
        rl.addWidget(self.stack, 1)
        self.setCentralWidget(root)

        # integrações entre modos
        self.editor.sendToBoard.connect(self.board.add_array)
        self.photos.openInEditor.connect(self._to_editor)
        self.create.openInEditor.connect(self._to_editor)
        self.create.sendToBoard.connect(self.board.add_array)

        self.busy_bar = QProgressBar()
        self.busy_bar.setRange(0, 0)
        self.busy_bar.setFixedWidth(160)
        self.busy_bar.setVisible(False)
        self.busy_lab = QLabel("")
        self.statusBar().addPermanentWidget(self.busy_lab)
        self.statusBar().addPermanentWidget(self.busy_bar)
        self._busy = 0
        self._toast = Toast(self)
        self.setAcceptDrops(True)

        geo = self.settings.value("window/geometry")
        if geo is not None:
            self.restoreGeometry(geo)
        last = self.settings.value("mode", "home")
        folder = self.settings.value("photos/folder")
        if folder and os.path.isdir(folder):
            QTimer.singleShot(300, lambda: self.photos.load_folder(folder))
        self.switch_mode(last if last in self.modes else "home")
        self.set_compact(self.settings.value("ui/compact", "false") == "true")
        self._assistant = None
        QTimer.singleShot(800, self.setup_llm)

    # ------------------------------------------------------------ IA do sistema / assistente
    def setup_llm(self):
        from ..core import assistant
        from .common import run_async
        mode = self.settings.value("ai/llm_mode", "auto")
        if mode == "off":
            self.llm = None
            return
        if mode == "custom":
            url, model = self.settings.value("ai/llm_url", ""), self.settings.value("ai/llm_model", "")
            self.llm = assistant.LLM(url, model, self.settings.value("ai/llm_key", "")) if url and model else None
            return

        def found(svc):
            for name, url, models in svc:
                if models:
                    self.llm = assistant.LLM(url, models[0])
                    self.statusBar().showMessage("IA do sistema conectada: %s (%s)" % (models[0], name), 6000)
                    return
        run_async(self, assistant.detect_services, found, 0.8, on_fail=lambda m: None)

    def show_assistant(self):
        from .assistant_ui import AssistantDialog
        if self._assistant is None:
            self._assistant = AssistantDialog(self)
        self._assistant.show()
        self._assistant.raise_()
        self._assistant.activateWindow()

    def show_prefs(self):
        from .prefs import PrefsDialog
        PrefsDialog(self).exec_()

    def run_actions(self, acts):
        w = self.modes.get(self.current_mode)
        if not hasattr(w, "execute_actions"):
            w = self.editor
            if self.editor.doc is not None:
                self.switch_mode("editor")
        w.execute_actions(acts)

    def dispatch_global(self, a):
        if a.get("action") == "generate":
            self.create.generate_from(a.get("prompt", ""), a.get("style", "illustration"))
        elif a.get("action") == "note":
            self.switch_mode("board")
            self.board.execute_actions([a])

    def set_compact(self, on):
        for b in list(self.mode_buttons.values()) + self.extra_buttons:
            b.setToolButtonStyle(Qt.ToolButtonIconOnly if on else Qt.ToolButtonTextUnderIcon)
            b.setFixedSize(48 if on else 72, 44 if on else (62 if b in self.mode_buttons.values() else 52))
        self.mode_bar.setFixedWidth(60 if on else 84)

    # ------------------------------------------------------------ modos
    def switch_mode(self, mid):
        w = self.modes[mid]
        self.stack.setCurrentWidget(w)
        self.mode_buttons[mid].setChecked(True)
        self.settings.setValue("mode", mid)
        self.current_mode = mid
        self.setWindowTitle("%s — %s" % (APP_NAME, w.title))
        self.rebuild_menus()
        if mid == "home":
            self.home.refresh()

    def rebuild_menus(self):
        mb = self.menuBar()
        mb.clear()
        w = self.modes[self.current_mode]
        if hasattr(w, "build_menus"):
            w.build_menus(mb)
        else:
            f = mb.addMenu("&Arquivo")
            self.act(f, "Abrir…", lambda: (self.switch_mode("editor"), self.editor.action_open()), "Ctrl+O", "open")
            self.recent_menu(f)
            f.addSeparator()
            self.act(f, "Sair", self.close, "Ctrl+Q")
            v = mb.addMenu("E&xibir")
            self.view_menu_common(v)
        h = mb.addMenu("Aj&uda")
        self.act(h, "Assistente…", self.show_assistant, None, "magic")
        self.act(h, "Preferências…", self.show_prefs, None, "settings")
        self.act(h, "Atalhos de teclado", self.show_shortcuts, "F1")
        self.act(h, "Sobre o PixelLab", self.about)

    def act(self, menu, text, fn, shortcut=None, icon=None):
        a = QAction(text, self)
        if icon:
            a.setIcon(theme.icon(icon, 16))
        if shortcut:
            a.setShortcut(QKeySequence(shortcut))
        a.triggered.connect(lambda _=False: fn())
        menu.addAction(a)
        return a

    def recent_menu(self, menu):
        rm = menu.addMenu("Abrir recente")
        files = self.recent_files()
        if not files:
            a = rm.addAction("(vazio)")
            a.setEnabled(False)
        for p in files:
            rm.addAction(os.path.basename(p), lambda p=p: self.open_any(p))
        return rm

    def view_menu_common(self, v):
        v.addSeparator()
        self.act(v, "Tela cheia", self.toggle_full, "F11")
        self.act(v, "Alternar tema claro/escuro", self.toggle_theme, None, "theme")

    # ------------------------------------------------------------ arquivos
    def recent_files(self):
        r = self.settings.value("recent", []) or []
        if isinstance(r, str):
            r = [r]
        return [p for p in r if os.path.exists(p)][:12]

    def add_recent(self, path):
        path = os.path.abspath(path)
        r = [p for p in self.recent_files() if p != path]
        self.settings.setValue("recent", [path] + r[:11])

    def last_dir(self):
        d = self.settings.value("last_dir") or os.path.expanduser("~")
        return d if os.path.isdir(d) else os.path.expanduser("~")

    def set_last_dir(self, path):
        self.settings.setValue("last_dir", os.path.dirname(os.path.abspath(path)))

    def open_any(self, path):
        low = path.lower()
        if os.path.isdir(path):
            self.switch_mode("photos")
            self.photos.load_folder(path)
        elif low.endswith(".plboard"):
            self.switch_mode("board")
            import shutil
            import time
            dst = os.path.join(self.board.boards_dir(), "quadro-%d.plboard" % int(time.time() * 1000))
            shutil.copy(path, dst)
            self.board.refresh_boards()
            self.board.open_board(dst)
        elif self.current_mode == "photos" and not low.endswith(".plab"):
            self.photos.open_path(path)
        else:
            self.switch_mode("editor")
            self.editor.open_path(path)

    def _to_editor(self, arr, name):
        self.editor.open_array(arr, name)
        self.switch_mode("editor")

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        for u in e.mimeData().urls():
            p = u.toLocalFile()
            if p:
                self.open_any(p)

    # ------------------------------------------------------------ status
    def busy(self, text):
        self._busy += 1
        self.busy_lab.setText(text)
        self.busy_bar.setVisible(True)
        QApplication.setOverrideCursor(Qt.BusyCursor)

    def idle(self):
        self._busy = max(0, self._busy - 1)
        if self._busy == 0:
            self.busy_lab.setText("")
            self.busy_bar.setVisible(False)
        if QApplication.overrideCursor() is not None:
            QApplication.restoreOverrideCursor()

    def toast(self, text):
        self._toast.show_text(text)

    # ------------------------------------------------------------ outros
    def toggle_theme(self):
        name = "light" if theme._current["name"] == "dark" else "dark"
        self.settings.setValue("theme", name)
        theme.apply_theme(QApplication.instance(), name)
        for mid, b in self.mode_buttons.items():
            b.setIcon(theme.icon({"home": "home"}.get(mid, mid), 26))
        self.rebuild_menus()
        self.update()
        self.toast("Tema %s aplicado — os ícones das ferramentas se atualizam ao reiniciar" % ("claro" if name == "light" else "escuro"))

    def toggle_full(self):
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    def about(self):
        QMessageBox.about(self, "Sobre o PixelLab",
                          "<h2>PixelLab %s</h2>"
                          "<p>Editor de imagens em camadas, revelador de fotos, quadro criativo infinito "
                          "e gerador de imagens — em um só aplicativo.</p>"
                          "<p>Funciona no Debian, Ubuntu e FreeBSD (i386, x86_64, ARM e RISC-V), com aceleração "
                          "gráfica e IA local, sem precisar de internet.</p>"
                          "<p>Software livre sob a licença MIT.</p>" % __version__)

    def show_shortcuts(self):
        QMessageBox.information(self, "Atalhos de teclado", (
            "<b>Geral</b><br>Alt+1…5: trocar de modo • Ctrl+K: assistente • Ctrl+,: preferências • F11: tela cheia • "
            "Ctrl+Z / Ctrl+Shift+Z: desfazer/refazer • duplo clique numa divisória recolhe o painel<br><br>"
            "<b>Editor</b><br>V mover • M seleção • L laço • W varinha • C recortar • B pincel • E borracha • "
            "J reparar • G balde • U formas • T texto • I conta-gotas • H mão • X trocar cores<br>"
            "[ e ] tamanho do pincel • Espaço+arrastar: mover visualização • Ctrl+A/D/I: selecionar tudo/desmarcar/inverter<br>"
            "Ctrl+J duplicar camada • Ctrl+M mesclar • Ctrl+E exportar • Ctrl+S salvar projeto<br><br>"
            "<b>Fotos</b><br>← → foto anterior/próxima • \\ comparar • C recortar • Ctrl+Shift+A aprimorar • "
            "Ctrl+Shift+C/V copiar/colar ajustes<br><br>"
            "<b>Quadro</b><br>N nota • T texto • L conector • P caneta • V selecionar • Delete excluir • Ctrl+D duplicar<br><br>"
            "<b>Criar</b><br>Ctrl+Enter criar • Ctrl+Shift+Enter mais variações"))

    def closeEvent(self, e):
        if self.editor.has_unsaved():
            r = QMessageBox.question(self, "Sair", "Há documentos no Editor com alterações não salvas. Sair mesmo assim?",
                                     QMessageBox.Yes | QMessageBox.No)
            if r != QMessageBox.Yes:
                e.ignore()
                return
        try:
            self.board.save_board()
            self.photos._flush_save()
        except Exception:
            pass
        self.settings.setValue("window/geometry", self.saveGeometry())
        e.accept()
