"""Janela do assistente (Ctrl+K): peça em linguagem natural, em qualquer modo."""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLineEdit, QLabel, QListWidget,
                             QListWidgetItem, QPushButton, QTextBrowser)

from ..core import assistant
from . import theme
from .common import run_async


class AssistantDialog(QDialog):
    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self.setWindowTitle("Assistente do PixelLab")
        self.setMinimumSize(560, 420)
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        ic = QLabel()
        ic.setPixmap(theme.icon("magic", 26, theme.ACCENT).pixmap(26, 26))
        top.addWidget(ic)
        t = QLabel("O que você quer fazer?")
        t.setObjectName("H2")
        top.addWidget(t, 1)
        lay.addLayout(top)
        self.engine = QLabel()
        self.engine.setObjectName("Muted")
        self.engine.setWordWrap(True)
        lay.addWidget(self.engine)
        self.input = QLineEdit()
        self.input.setPlaceholderText("Ex.: remova o fundo e aplique aquarela • céu mais azul • amplie 4x")
        self.input.setMinimumHeight(38)
        self.input.returnPressed.connect(self.run)
        lay.addWidget(self.input)
        self.log = QTextBrowser()
        self.log.setOpenLinks(False)
        lay.addWidget(self.log, 1)
        lab = QLabel("Sugestões")
        lab.setObjectName("Section")
        lay.addWidget(lab)
        self.sugg = QListWidget()
        self.sugg.setMaximumHeight(120)
        for e in assistant.EXAMPLES:
            self.sugg.addItem(QListWidgetItem(e))
        self.sugg.itemClicked.connect(lambda it: (self.input.setText(it.text()), self.run()))
        lay.addWidget(self.sugg)
        self.refresh_engine()

    def refresh_engine(self):
        llm = self.main.llm
        if llm is not None:
            self.engine.setText("Usando a IA do sistema: %s em %s (com intérprete offline de reserva)." % (llm.model, llm.base))
        else:
            self.engine.setText("Intérprete offline (português e inglês). Instale um modelo local como o Ollama "
                                "para pedidos mais livres — ele é detectado automaticamente.")

    def showEvent(self, e):
        super().showEvent(e)
        self.refresh_engine()
        self.input.setFocus()
        self.input.selectAll()

    def run(self):
        text = self.input.text().strip()
        if not text:
            return
        self.log.append("<p><b>Você:</b> %s</p>" % text.replace("<", "&lt;"))
        llm = self.main.llm
        mode = getattr(self.main, "current_mode", "editor")
        self.input.setEnabled(False)

        def done(res):
            acts, reply, how = res
            self.input.setEnabled(True)
            self.input.clear()
            self.input.setFocus()
            color = theme.colors()["muted"]
            self.log.append("<p><b>PixelLab:</b> %s <span style='color:%s'>(%s)</span></p>" % (reply, color, how))
            if acts:
                self.main.run_actions(acts)

        def fail(msg):
            self.input.setEnabled(True)
            self.log.append("<p>Erro: %s</p>" % msg)
        run_async(self, assistant.interpret, done, text, llm, mode, on_fail=fail)
