"""Modo Criar: gera imagens a partir de uma descrição, em vários estilos."""
import os

import numpy as np
from PyQt5.QtCore import Qt, QSize, pyqtSignal, QTimer
from PyQt5.QtGui import QIcon, QPixmap, QColor
from PyQt5.QtWidgets import (QWidget, QHBoxLayout, QVBoxLayout, QPlainTextEdit, QPushButton, QLabel,
                             QComboBox, QFrame, QGridLayout, QListWidget, QListWidgetItem, QListView,
                             QLineEdit, QSpinBox, QFileDialog, QMessageBox, QToolButton, QButtonGroup,
                             QScrollArea, QSizePolicy, QCheckBox)

from ..core import generate as G
from ..core.imaging import load_image, pil_to_np, save_image, fit_preview
from . import theme
from .common import run_async, np_to_pixmap, section_label, ImageView
from .widgets import Splitter, FlowBar

SIZES = [("Paisagem", (768, 512)), ("Quadrado", (640, 640)), ("Retrato", (512, 768)), ("Panorama", (1024, 440))]


class FlowRow(QWidget):
    """Linha de "chips" com quebra simples em grade."""

    def __init__(self, items, on_click, cols=1):
        super().__init__()
        g = QGridLayout(self)
        g.setContentsMargins(0, 0, 0, 0)
        g.setSpacing(4)
        for i, t in enumerate(items):
            b = QPushButton(t)
            b.setStyleSheet("text-align: left; padding: 4px 8px; font-size: 9pt;")
            b.setToolTip(t)
            b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            b.clicked.connect(lambda _=False, t=t: on_click(t))
            g.addWidget(b, i // cols, i % cols)


class CreateMode(QWidget):
    title = "Criar"
    openInEditor = pyqtSignal(object, str)
    sendToBoard = pyqtSignal(object)

    def __init__(self, main):
        super().__init__()
        self.main = main
        self.results = []
        self.base_image = None
        self.style = "illustration"
        self.variation = 0
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.split = Splitter("create")
        lay.addWidget(self.split)

        # ---- painel de criação
        side = QFrame()
        side.setObjectName("SideL")
        side.setMinimumWidth(260)
        outer = QVBoxLayout(side)
        outer.setContentsMargins(0, 0, 0, 0)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        sl = QVBoxLayout(inner)
        sl.setContentsMargins(12, 12, 12, 12)
        t = QLabel("Descreva sua imagem")
        t.setObjectName("H2")
        sl.addWidget(t)
        self.prompt = QPlainTextEdit()
        self.prompt.setPlaceholderText("Ex.: pôr do sol nas montanhas com floresta e lago")
        self.prompt.setFixedHeight(90)
        sl.addWidget(self.prompt)
        sl.addWidget(section_label("Ideias"))
        sl.addWidget(FlowRow(G.SUGGESTIONS[:6], self._suggest))

        sl.addWidget(section_label("Estilo"))
        grid = QWidget()
        gl = QGridLayout(grid)
        gl.setContentsMargins(0, 0, 0, 0)
        gl.setSpacing(6)
        self.style_group = QButtonGroup(self)
        self.style_btns = {}
        for i, (sid, name) in enumerate(G.STYLES):
            b = QToolButton()
            b.setCheckable(True)
            b.setText(name)
            b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            b.setIconSize(QSize(88, 60))
            b.setFixedSize(QSize(92, 90))
            b.setIconSize(QSize(84, 56))
            b.setStyleSheet("QToolButton { border: 2px solid transparent; border-radius: 10px; font-size: 8pt; }"
                            "QToolButton:checked { border: 2px solid %s; background: transparent; color: %s; }"
                            % (theme.ACCENT, theme.colors()["text"]))
            b.clicked.connect(lambda _=False, s=sid: self._set_style(s))
            self.style_group.addButton(b)
            self.style_btns[sid] = b
            gl.addWidget(b, i // 3, i % 3)
        self.style_btns["illustration"].setChecked(True)
        sl.addWidget(grid)

        sl.addWidget(section_label("Formato"))
        self.size = QComboBox()
        for n, s in SIZES:
            self.size.addItem("%s  (%d×%d)" % (n, s[0], s[1]), s)
        sl.addWidget(self.size)
        row = QHBoxLayout()
        row.addWidget(QLabel("Variações"))
        self.count = QSpinBox()
        self.count.setRange(1, 4)
        self.count.setValue(4)
        row.addWidget(self.count)
        row.addStretch(1)
        sl.addLayout(row)

        sl.addWidget(section_label("Foto como base (opcional)"))
        brow = QHBoxLayout()
        self.base_btn = QPushButton("Escolher foto…")
        self.base_btn.clicked.connect(self.choose_base)
        self.base_clear = QPushButton("Remover")
        self.base_clear.clicked.connect(self.clear_base)
        self.base_clear.setEnabled(False)
        brow.addWidget(self.base_btn, 1)
        brow.addWidget(self.base_clear)
        sl.addLayout(brow)
        self.base_lab = QLabel("Transforma a foto no estilo escolhido.")
        self.base_lab.setObjectName("Muted")
        self.base_lab.setWordWrap(True)
        sl.addWidget(self.base_lab)

        sl.addWidget(section_label("Motor de geração"))
        self.engine = QComboBox()
        self.engine.addItem("Local (offline, instantâneo)", "local")
        self.engine.addItem("Stable Diffusion (AUTOMATIC1111/Forge)", "sd")
        self.engine.addItem("Servidor compatível com OpenAI (LocalAI offline ou serviço online)", "openai")
        self.engine.currentIndexChanged.connect(self._engine)
        sl.addWidget(self.engine)
        self.sd_box = QWidget()
        sb = QVBoxLayout(self.sd_box)
        sb.setContentsMargins(0, 0, 0, 0)
        self.sd_url = QLineEdit(self.main.settings.value("create/sd_url", "http://127.0.0.1:7860"))
        self.sd_url.setPlaceholderText("http://127.0.0.1:7860")
        sb.addWidget(self.sd_url)
        self.oa_model = QLineEdit(self.main.settings.value("create/oa_model", "stablediffusion"))
        self.oa_model.setPlaceholderText("modelo (ex.: stablediffusion, dall-e-3)")
        self.oa_key = QLineEdit(self.main.settings.value("create/oa_key", ""))
        self.oa_key.setPlaceholderText("chave de API (só para serviços online)")
        self.oa_key.setEchoMode(QLineEdit.Password)
        sb.addWidget(self.oa_model)
        sb.addWidget(self.oa_key)
        trow = QHBoxLayout()
        test = QPushButton("Testar conexão")
        test.clicked.connect(self.test_sd)
        self.sd_status = QLabel("")
        self.sd_status.setObjectName("Muted")
        trow.addWidget(test)
        trow.addWidget(self.sd_status, 1)
        sb.addLayout(trow)
        info = QLabel("Compatível com AUTOMATIC1111, Forge e similares iniciados com --api. "
                      "Nada é enviado à internet: o servidor roda no seu computador ou na sua rede.")
        info.setWordWrap(True)
        info.setObjectName("Muted")
        sb.addWidget(info)
        self.sd_box.setVisible(False)
        sl.addWidget(self.sd_box)
        sl.addStretch(1)
        sc.setWidget(inner)
        outer.addWidget(sc, 1)
        gen_wrap = QWidget()
        gw = QVBoxLayout(gen_wrap)
        gw.setContentsMargins(12, 8, 12, 12)
        self.gen_btn = QPushButton("  Criar imagens")
        self.gen_btn.setIcon(theme.icon("create", 20, "white"))
        self.gen_btn.setObjectName("Magic")
        self.gen_btn.setMinimumHeight(42)
        self.gen_btn.clicked.connect(self.generate)
        gw.addWidget(self.gen_btn)
        self.improve = QCheckBox("Enriquecer a descrição com a IA do sistema")
        self.improve.setToolTip("Usa o modelo de linguagem local (Ollama, llama.cpp…) quando disponível")
        gw.addWidget(self.improve)
        outer.addWidget(gen_wrap)
        self.split.addWidget(side)

        # ---- resultados
        center = QWidget()
        cv = QVBoxLayout(center)
        cv.setContentsMargins(0, 0, 0, 0)
        cv.setSpacing(0)
        bar = FlowBar()
        bl = bar.flow
        self.res_lab = QLabel("Suas criações aparecerão aqui")
        self.res_lab.setObjectName("H2")
        bl.addWidget(self.res_lab)
        bl.addStretch(1)
        self.more_btn = QPushButton("Mais variações")
        self.more_btn.clicked.connect(self.more)
        self.edit_btn = QPushButton("Abrir no Editor")
        self.edit_btn.clicked.connect(self.to_editor)
        self.board_btn = QPushButton("Enviar ao Quadro")
        self.board_btn.clicked.connect(self.to_board)
        self.vec_btn = QPushButton("Vetorizar (SVG)…")
        self.vec_btn.clicked.connect(self.vectorize)
        self.save_btn = QPushButton("  Salvar…")
        self.save_btn.setObjectName("Primary")
        self.save_btn.setIcon(theme.icon("save", 18, "white"))
        self.save_btn.clicked.connect(self.save)
        for b in (self.more_btn, self.edit_btn, self.board_btn, self.vec_btn, self.save_btn):
            b.setEnabled(False)
            bl.addWidget(b)
        cv.addWidget(bar)
        self.view = ImageView()
        self.view.placeholder = "Escreva uma descrição à esquerda e clique em “Criar imagens” ✨"
        cv.addWidget(self.view, 1)
        self.strip = QListWidget()
        self.strip.setViewMode(QListView.IconMode)
        self.strip.setFlow(QListView.LeftToRight)
        self.strip.setWrapping(False)
        self.strip.setIconSize(QSize(150, 100))
        self.strip.setFixedHeight(130)
        self.strip.setMovement(QListView.Static)
        self.strip.currentRowChanged.connect(self._pick)
        cv.addWidget(self.strip)
        self.split.addWidget(center)
        self.split.setStretchFactor(1, 1)
        self.split.restore([340, 1000])

        QTimer.singleShot(200, self._style_previews)

    # ------------------------------------------------------------------
    def _style_previews(self):
        def work():
            scene = G.compose_scene("pôr do sol nas montanhas com floresta", 176, 120, 3)
            return [(sid, G.stylize(scene, sid)) for sid, _ in G.STYLES]

        def done(res):
            for sid, arr in res:
                self.style_btns[sid].setIcon(QIcon(np_to_pixmap(arr)))
        run_async(self, work, done, on_fail=lambda m: None)

    def _suggest(self, t):
        self.prompt.setPlainText(t)

    def _set_style(self, s):
        self.style = s
        if self.base_image is not None and self.results:
            self.generate()

    def _engine(self):
        e = self.engine.currentData()
        self.sd_box.setVisible(e in ("sd", "openai"))
        self.oa_model.setVisible(e == "openai")
        self.oa_key.setVisible(e == "openai")
        if e == "openai" and self.sd_url.text().endswith(":7860"):
            self.sd_url.setText("http://127.0.0.1:8080")

    def test_sd(self):
        url = self.sd_url.text().strip()
        self.sd_status.setText("Testando…")
        run_async(self, G.check_sd, lambda ok: self.sd_status.setText("✔ Conectado" if ok else "✖ Sem resposta"), url)

    def choose_base(self):
        from ..core import formats
        p, _ = QFileDialog.getOpenFileName(self, "Foto base", self.main.last_dir(), formats.open_filter(False))
        if p:
            self.set_base(fit_preview(pil_to_np(load_image(p)), 1024), os.path.basename(p))

    def set_base(self, arr, name="imagem"):
        self.base_image = arr
        self.base_lab.setText("Base: %s — a foto será recriada no estilo escolhido." % name)
        self.base_clear.setEnabled(True)

    def clear_base(self):
        self.base_image = None
        self.base_lab.setText("Transforma a foto no estilo escolhido.")
        self.base_clear.setEnabled(False)

    # ------------------------------------------------------------------
    def generate(self, more=False):
        prompt = self.prompt.toPlainText().strip()
        if not prompt and self.base_image is None:
            self.prompt.setFocus()
            self.main.toast("Escreva uma descrição ou escolha uma foto base")
            return
        if not more:
            self.variation = 0
        size = self.size.currentData()
        n = self.count.value()
        style = self.style
        engine = self.engine.currentData()
        url = self.sd_url.text().strip()
        self.main.settings.setValue("create/sd_url", url)
        oa_model, oa_key = self.oa_model.text().strip(), self.oa_key.text().strip()
        self.main.settings.setValue("create/oa_model", oa_model)
        llm = self.main.llm if self.improve.isChecked() else None
        base = self.base_image
        start = self.variation
        self.variation += n

        def work():
            out = []
            p = prompt
            if llm is not None and p:
                from ..core.assistant import improve_prompt
                p = improve_prompt(p, llm)
            for i in range(start, start + n):
                if engine == "openai":
                    img = G.generate_openai(url, oa_key, oa_model, p or "photo", size, i)
                elif engine == "sd":
                    img = G.generate_sd(url, p or "photo", style, size, i, init_image=base)
                elif base is not None:
                    from ..core import effects
                    b = base
                    if i % 4 == 1:
                        b = effects.glow(b, 6, 30)
                    elif i % 4 == 2:
                        from ..core.adjustments import apply
                        b = apply(b, {"vibrance": 40, "contrast": 15}, with_geometry=False)
                    elif i % 4 == 3:
                        from ..core.adjustments import apply
                        b = apply(b, {"temperature": 25, "fade": 15}, with_geometry=False)
                    img = G.stylize(b, style)
                else:
                    img = G.generate_local(p, style, size, i)
                out.append(img)
            return out

        def done(imgs):
            self.gen_btn.setEnabled(True)
            self.gen_btn.setText("  Criar imagens")
            if not more:
                self.results = []
                self.strip.clear()
            for img in imgs:
                self.results.append((img, prompt))
                it = QListWidgetItem(QIcon(np_to_pixmap(fit_preview(img, 300))), "")
                self.strip.addItem(it)
            self.strip.setCurrentRow(len(self.results) - len(imgs))
            self.res_lab.setText("“%s” — %s" % (prompt[:60] or "foto base", dict(G.STYLES)[style]))
            for b in (self.more_btn, self.edit_btn, self.board_btn, self.vec_btn, self.save_btn):
                b.setEnabled(True)

        def fail(msg):
            self.gen_btn.setEnabled(True)
            self.gen_btn.setText("  Criar imagens")
            QMessageBox.warning(self, "Criar", "Não foi possível gerar as imagens.\n\n%s\n\n"
                                               "Se estiver usando Stable Diffusion, verifique se o servidor está "
                                               "rodando com a opção --api." % msg)
        self.gen_btn.setEnabled(False)
        self.gen_btn.setText("  Criando…")
        run_async(self, work, done, status="Criando imagens…", on_fail=fail)

    def more(self):
        self.generate(more=True)

    def _pick(self, row):
        if 0 <= row < len(self.results):
            self.view.set_image(self.results[row][0], keep_view=False)

    def current(self):
        r = self.strip.currentRow()
        return self.results[r] if 0 <= r < len(self.results) else (None, "")

    def vectorize(self):
        img, p = self.current()
        if img is not None:
            from .dialogs import VectorizeDialog
            VectorizeDialog(self, lambda: img, None, (p[:30] or "criacao").replace(" ", "-")).exec_()

    def to_editor(self):
        img, p = self.current()
        if img is not None:
            self.openInEditor.emit(img, (p[:30] or "Criação"))

    def to_board(self):
        img, _ = self.current()
        if img is not None:
            self.sendToBoard.emit(img)

    def save(self):
        img, p = self.current()
        if img is None:
            return
        import re
        name = re.sub(r"[^\w\- ]+", "", p)[:40].strip() or "criacao"
        path, _ = QFileDialog.getSaveFileName(self, "Salvar imagem", os.path.join(self.main.last_dir(), name + ".png"),
                                              "PNG (*.png);;JPEG (*.jpg);;WebP (*.webp);;TIFF (*.tif);;SVG vetorizado (*.svg);;PDF (*.pdf)")
        if path:
            if "." not in os.path.basename(path):
                path += ".png"
            save_image(img, path)
            self.main.set_last_dir(path)
            self.main.toast("Imagem salva")

    def generate_from(self, prompt, style="illustration"):
        self.prompt.setPlainText(prompt)
        if style in self.style_btns:
            self.style = style
            self.style_btns[style].setChecked(True)
        self.main.switch_mode("create")
        self.generate()

    def execute_actions(self, acts, report=None):
        for a in acts:
            if a.get("action") == "generate":
                self.generate_from(a.get("prompt", ""), a.get("style", self.style))
            elif a.get("action") == "note":
                self.main.dispatch_global(a)
            elif a.get("action") == "effect" and self.current()[0] is not None:
                self.openInEditor.emit(self.current()[0], "Criação")
                self.main.editor.execute_actions([a])
        if report:
            report()

    def build_menus(self, menubar):
        m = self.main
        f = menubar.addMenu("&Arquivo")
        m.act(f, "Criar imagens", self.generate, "Ctrl+Return", "create")
        m.act(f, "Mais variações", self.more, "Ctrl+Shift+Return")
        m.act(f, "Escolher foto base…", self.choose_base, "Ctrl+O", "image")
        f.addSeparator()
        m.act(f, "Salvar imagem…", self.save, "Ctrl+S", "save")
        m.act(f, "Vetorizar (SVG)…", self.vectorize, None, "pen")
        m.act(f, "Abrir no Editor", self.to_editor, None, "editor")
        m.act(f, "Enviar ao Quadro", self.to_board, None, "board")
        f.addSeparator()
        m.act(f, "Sair", m.close, "Ctrl+Q")
        v = menubar.addMenu("E&xibir")
        m.act(v, "Ajustar à janela", self.view.fit, "Ctrl+0", "fit")
        m.view_menu_common(v)
