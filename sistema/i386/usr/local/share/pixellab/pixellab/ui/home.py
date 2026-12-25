"""Tela inicial: atalhos para cada modo e arquivos recentes."""
import os

from PyQt5.QtCore import Qt, QSize, pyqtSignal
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QGridLayout,
                             QListWidget, QListWidgetItem, QPushButton, QScrollArea)

from .. import __version__
from . import theme
from .common import section_label


class Card(QFrame):
    clicked = pyqtSignal()

    def __init__(self, icon, title, text):
        super().__init__()
        self.setObjectName("Card")
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumSize(220, 150)
        l = QVBoxLayout(self)
        l.setContentsMargins(18, 16, 18, 16)
        ic = QLabel()
        ic.setPixmap(theme.icon(icon, 34, theme.ACCENT).pixmap(QSize(34, 34)))
        l.addWidget(ic)
        t = QLabel(title)
        t.setObjectName("H2")
        l.addWidget(t)
        d = QLabel(text)
        d.setWordWrap(True)
        d.setObjectName("Muted")
        l.addWidget(d)
        l.addStretch(1)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicked.emit()


class HomeMode(QWidget):
    title = "Início"

    def __init__(self, main):
        super().__init__()
        self.main = main
        sc = QScrollArea(self)
        sc.setWidgetResizable(True)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(sc)
        inner = QWidget()
        sc.setWidget(inner)
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(48, 36, 48, 36)
        lay.setSpacing(14)
        hdr = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(theme.app_icon().pixmap(QSize(64, 64)))
        hdr.addWidget(logo)
        tt = QVBoxLayout()
        t = QLabel("PixelLab")
        t.setObjectName("Title")
        s = QLabel("Edite, revele, organize e crie — tudo em um só lugar.")
        s.setObjectName("Muted")
        tt.addWidget(t)
        tt.addWidget(s)
        hdr.addLayout(tt)
        hdr.addStretch(1)
        lay.addLayout(hdr)
        lay.addSpacing(10)
        lay.addWidget(section_label("Comece por aqui"))
        grid = QGridLayout()
        grid.setSpacing(14)
        cards = [
            ("editor", "Editar imagem", "Camadas, pincéis, seleções, formas, texto, efeitos e remoção de fundo.",
             lambda: (main.switch_mode("editor"), main.editor.action_open())),
            ("plus", "Nova composição", "Comece uma tela em branco para criar um design do zero.",
             lambda: (main.switch_mode("editor"), main.editor.action_new())),
            ("photos", "Revelar fotos", "Biblioteca, aprimoramento automático, looks, curvas, recorte e lote.",
             lambda: main.switch_mode("photos")),
            ("board", "Quadro de ideias", "Tela infinita com notas, formas, imagens, conectores e desenho livre.",
             lambda: main.switch_mode("board")),
            ("create", "Criar com IA", "Descreva uma cena e gere imagens em vários estilos, inclusive offline.",
             lambda: main.switch_mode("create")),
            ("subject", "Remover fundo", "Abra uma foto e deixe só o objeto principal em um clique.",
             self._remove_bg),
        ]
        for i, (ic, title, text, fn) in enumerate(cards):
            c = Card(ic, title, text)
            c.clicked.connect(fn)
            grid.addWidget(c, i // 3, i % 3)
        lay.addLayout(grid)
        lay.addSpacing(8)
        lay.addWidget(section_label("Recentes"))
        self.recent = QListWidget()
        self.recent.setMinimumHeight(160)
        self.recent.itemActivated.connect(self._open_recent)
        self.recent.itemDoubleClicked.connect(self._open_recent)
        lay.addWidget(self.recent)
        tips = QLabel("Dicas: arraste imagens para qualquer modo • Espaço + arrastar move a visualização • "
                      "A roda do mouse aproxima • Duplo clique em uma nota do quadro para escrever")
        tips.setWordWrap(True)
        tips.setObjectName("Muted")
        lay.addWidget(tips)
        ver = QLabel("Versão %s — software livre (licença MIT)" % __version__)
        ver.setObjectName("Muted")
        lay.addWidget(ver)
        lay.addStretch(1)
        self.refresh()

    def refresh(self):
        self.recent.clear()
        for p in self.main.recent_files():
            it = QListWidgetItem(theme.icon("image", 18), "%s   —   %s" % (os.path.basename(p), os.path.dirname(p)))
            it.setData(Qt.UserRole, p)
            self.recent.addItem(it)
        if not self.recent.count():
            it = QListWidgetItem("Nenhum arquivo recente ainda")
            it.setFlags(Qt.NoItemFlags)
            self.recent.addItem(it)

    def _open_recent(self, it):
        p = it.data(Qt.UserRole)
        if p:
            self.main.open_any(p)

    def _remove_bg(self):
        self.main.switch_mode("editor")
        before = len(self.main.editor.docs)
        self.main.editor.action_open()
        if len(self.main.editor.docs) > before:
            self.main.editor.smart_remove_bg()
