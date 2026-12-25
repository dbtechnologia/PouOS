"""Preferências: aparência, desempenho (perfil do computador), IA e integração com o sistema."""
import os
import sys

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QComboBox, QSpinBox, QCheckBox,
                             QLabel, QPushButton, QLineEdit, QTableWidget, QTableWidgetItem, QHeaderView,
                             QDialogButtonBox, QWidget, QMessageBox, QApplication)

from ..core import hw, assistant
from ..core.ai import engine
from . import theme, accel
from .widgets import ResponsiveTabs
from .dialogs import ModelsDialog
from .common import run_async


class PrefsDialog(QDialog):
    def __init__(self, main):
        super().__init__(main)
        self.main = main
        st = main.settings
        self.setWindowTitle("Preferências")
        self.setMinimumSize(640, 520)
        lay = QVBoxLayout(self)
        tabs = ResponsiveTabs()
        lay.addWidget(tabs, 1)

        # --- Aparência
        ap = QWidget()
        f = QFormLayout(ap)
        self.theme = QComboBox()
        self.theme.addItem("Escuro", "dark")
        self.theme.addItem("Claro", "light")
        self.theme.setCurrentIndex(0 if st.value("theme", "dark") == "dark" else 1)
        f.addRow("Tema", self.theme)
        self.scale = QSpinBox()
        self.scale.setRange(75, 250)
        self.scale.setSingleStep(25)
        self.scale.setSuffix(" %")
        self.scale.setValue(int(float(st.value("ui/scale", 1.0)) * 100))
        f.addRow("Tamanho da interface", self.scale)
        self.compact = QCheckBox("Barra de modos compacta (só ícones)")
        self.compact.setChecked(st.value("ui/compact", "false") == "true")
        f.addRow(self.compact)
        n = QLabel("O tamanho da interface vale a partir da próxima abertura.")
        n.setObjectName("Muted")
        f.addRow(n)
        tabs.addTab(ap, theme.icon("theme", 16), "Aparência")

        # --- Desempenho
        de = QWidget()
        dl = QVBoxLayout(de)
        f2 = QFormLayout()
        self.gpu = QComboBox()
        for k, t in (("auto", "Automática (usa a placa de vídeo quando houver aceleração real)"),
                     ("on", "Sempre usar OpenGL"), ("off", "Desligada (desenho pelo processador)")):
            self.gpu.addItem(t, k)
        self.gpu.setCurrentIndex(max(0, self.gpu.findData(st.value("perf/gpu", "auto"))))
        f2.addRow("Aceleração gráfica", self.gpu)
        dl.addLayout(f2)
        dl.addWidget(QLabel("Este computador (otimização automática):"))
        tbl = QTableWidget(0, 2)
        tbl.horizontalHeader().setVisible(False)
        tbl.verticalHeader().setVisible(False)
        tbl.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        rows = hw.profile().summary()
        tbl.setRowCount(len(rows))
        for r, (k, v) in enumerate(rows):
            tbl.setItem(r, 0, QTableWidgetItem(k))
            tbl.setItem(r, 1, QTableWidgetItem(v))
        tbl.resizeColumnToContents(0)
        dl.addWidget(tbl, 1)
        tabs.addTab(de, theme.icon("settings", 16), "Desempenho")

        # --- IA
        ia = QWidget()
        il = QVBoxLayout(ia)
        f3 = QFormLayout()
        self.backend = QComboBox()
        for k, t in (("auto", "Automático (ONNX Runtime se instalado, senão OpenCV)"),
                     ("opencv", "Sempre OpenCV"), ("ort", "Preferir ONNX Runtime")):
            self.backend.addItem(t, k)
        self.backend.setCurrentIndex(max(0, self.backend.findData(st.value("ai/backend", "auto"))))
        f3.addRow("Mecanismo dos modelos", self.backend)
        mb = QPushButton("Gerenciar modelos de IA…")
        mb.clicked.connect(lambda: ModelsDialog(self).exec_())
        f3.addRow(mb)
        il.addLayout(f3)
        il.addWidget(QLabel("<b>IA do sistema</b> (modelo de linguagem local para o assistente)"))
        f4 = QFormLayout()
        self.llm_mode = QComboBox()
        for k, t in (("auto", "Detectar automaticamente (Ollama, llama.cpp, LocalAI, LM Studio…)"),
                     ("custom", "Endereço personalizado (local ou online)"), ("off", "Desligada (só intérprete offline)")):
            self.llm_mode.addItem(t, k)
        self.llm_mode.setCurrentIndex(max(0, self.llm_mode.findData(st.value("ai/llm_mode", "auto"))))
        f4.addRow("Modo", self.llm_mode)
        self.llm_url = QLineEdit(st.value("ai/llm_url", "http://127.0.0.1:11434"))
        self.llm_model = QLineEdit(st.value("ai/llm_model", ""))
        self.llm_model.setPlaceholderText("ex.: llama3.2, qwen2.5")
        self.llm_key = QLineEdit(st.value("ai/llm_key", ""))
        self.llm_key.setEchoMode(QLineEdit.Password)
        self.llm_key.setPlaceholderText("só para serviços online")
        f4.addRow("Endereço", self.llm_url)
        f4.addRow("Modelo", self.llm_model)
        f4.addRow("Chave", self.llm_key)
        il.addLayout(f4)
        row = QHBoxLayout()
        scan = QPushButton("Procurar agora")
        scan.clicked.connect(self.scan)
        self.scan_lab = QLabel(self._llm_text())
        self.scan_lab.setWordWrap(True)
        self.scan_lab.setObjectName("Muted")
        row.addWidget(scan)
        row.addWidget(self.scan_lab, 1)
        il.addLayout(row)
        il.addStretch(1)
        tabs.addTab(ia, theme.icon("magic", 16), "IA")

        # --- Integração
        it = QWidget()
        itl = QVBoxLayout(it)
        txt = QLabel(
            "<b>Menu de contexto do gerenciador de arquivos</b><br>Adiciona “Remover fundo”, “Remover textos”, "
            "“Aprimorar”, “Ampliar 2×” e “Vetorizar” ao clique direito em imagens (Nautilus/Files, Nemo, "
            "Caja, Dolphin e Thunar).<br><br><b>Serviço para a IA do sistema</b><br>"
            "<code>pixellab --servico</code> abre as ferramentas do PixelLab para agentes de IA do sistema "
            "(como a IA do pouOS) em http://127.0.0.1:7433, com manifesto em /tools e chave local.<br><br>"
            "<b>Linha de comando</b><br><code>pixellab --cli info</code> mostra tudo o que este computador oferece.")
        txt.setWordWrap(True)
        txt.setTextFormat(Qt.RichText)
        itl.addWidget(txt)
        b = QPushButton("Integrar ao gerenciador de arquivos (para este usuário)")
        b.clicked.connect(self.integrate)
        itl.addWidget(b)
        itl.addStretch(1)
        tabs.addTab(it, theme.icon("board", 16), "Integração")

        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Salvar")
        bb.button(QDialogButtonBox.Cancel).setText("Cancelar")
        bb.accepted.connect(self.save)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def _llm_text(self):
        llm = self.main.llm
        return ("Em uso: %s (%s)" % (llm.model, llm.base)) if llm else "Nenhuma IA do sistema em uso (o assistente usa o intérprete offline)."

    def scan(self):
        self.scan_lab.setText("Procurando…")
        run_async(self, assistant.detect_services, self._found, 1.5)

    def _found(self, svc):
        if not svc:
            self.scan_lab.setText("Nenhum modelo local encontrado. Ex.: instale o Ollama e rode “ollama pull llama3.2”.")
            return
        self.scan_lab.setText("Encontrado: " + "; ".join("%s em %s (%s)" % (n, u, ", ".join(m[:4]) or "sem modelos") for n, u, m in svc))
        n, u, m = svc[0]
        if self.llm_mode.currentData() != "custom":
            self.llm_url.setText(u)
            if m:
                self.llm_model.setText(m[0])

    def integrate(self):
        from .integration import install_user_actions
        done = install_user_actions()
        QMessageBox.information(self, "Integração", "Ações instaladas em:\n" + "\n".join(done))

    def save(self):
        st = self.main.settings
        old_theme = st.value("theme", "dark")
        st.setValue("theme", self.theme.currentData())
        st.setValue("ui/scale", self.scale.value() / 100.0)
        st.setValue("ui/compact", "true" if self.compact.isChecked() else "false")
        st.setValue("perf/gpu", self.gpu.currentData())
        st.setValue("ai/backend", self.backend.currentData())
        os.environ["PIXELLAB_AI_BACKEND"] = self.backend.currentData()
        engine.release_all()
        st.setValue("ai/llm_mode", self.llm_mode.currentData())
        st.setValue("ai/llm_url", self.llm_url.text().strip())
        st.setValue("ai/llm_model", self.llm_model.text().strip())
        st.setValue("ai/llm_key", self.llm_key.text().strip())
        self.main.setup_llm()
        self.main.set_compact(self.compact.isChecked())
        if self.theme.currentData() != old_theme:
            self.main.toggle_theme()
        self.accept()
