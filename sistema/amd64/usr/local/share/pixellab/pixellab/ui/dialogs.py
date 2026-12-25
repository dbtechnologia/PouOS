"""Janelas de efeito (com pré-visualização ao vivo), remoção de fundo e modelos de IA."""
import numpy as np
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QCheckBox, QComboBox,
                             QDialogButtonBox, QRadioButton, QButtonGroup, QToolButton, QColorDialog,
                             QTableWidget, QTableWidgetItem, QHeaderView, QFileDialog, QProgressBar,
                             QMessageBox, QFormLayout, QScrollArea, QWidget)

from ..core import effects
from ..core.imaging import resize
from ..core.ai import engine, segment
from . import theme
from .common import SliderRow, run_async, Worker


class ColorPick(QToolButton):
    def __init__(self, value, parent=None):
        super().__init__(parent)
        self.value = value
        self.setFixedSize(46, 24)
        self.clicked.connect(self._choose)
        self._paint()

    def _paint(self):
        self.setStyleSheet("background: %s; border-radius: 6px; border: 1px solid %s;" % (self.value, theme.colors()["border"]))

    def _choose(self):
        c = QColorDialog.getColor(QColor(self.value), self, "Cor")
        if c.isValid():
            self.value = c.name()
            self._paint()
            self.changed()

    def changed(self):
        pass


class EffectDialog(QDialog):
    """Ajuste os parâmetros vendo o resultado na imagem em tempo real."""

    def __init__(self, editor, eid):
        super().__init__(editor)
        self.editor = editor
        self.eid = eid
        e = effects.EFFECTS_BY_ID[eid]
        self.setWindowTitle(e[1])
        self.setWindowFlags(self.windowFlags() | Qt.Tool)
        self.setMinimumWidth(340)
        self.params = effects.defaults(eid)
        lay = QVBoxLayout(self)
        title = QLabel(e[1])
        title.setObjectName("H2")
        lay.addWidget(title)
        cat = QLabel(e[2] + (" — sem parâmetros" if not e[4] else ""))
        cat.setObjectName("Muted")
        lay.addWidget(cat)
        for spec in e[4]:
            k = spec["key"]
            if spec["type"] in ("int", "float"):
                lo, hi = spec["min"], spec["max"]
                if spec["type"] == "float":
                    lo, hi = float(lo), float(hi)
                row = SliderRow(k, spec["label"], lo, hi, spec["default"])
                row.valueChanged.connect(self._set)
                lay.addWidget(row)
            elif spec["type"] == "color":
                h = QHBoxLayout()
                h.addWidget(QLabel(spec["label"]))
                h.addStretch(1)
                cp = ColorPick(spec["default"])
                cp.changed = (lambda k=k, cp=cp: self._set(k, cp.value))
                h.addWidget(cp)
                lay.addLayout(h)
            elif spec["type"] == "bool":
                cb = QCheckBox(spec["label"])
                cb.setChecked(bool(spec["default"]))
                cb.toggled.connect(lambda v, k=k: self._set(k, v))
                lay.addWidget(cb)
        self.preview_cb = QCheckBox("Pré-visualizar na imagem")
        self.preview_cb.setChecked(True)
        self.preview_cb.toggled.connect(self._toggle_preview)
        lay.addWidget(self.preview_cb)
        self.new_layer = QCheckBox("Aplicar em uma nova camada")
        lay.addWidget(self.new_layer)
        sel = editor.canvas.selection is not None
        if sel:
            n = QLabel("O efeito será aplicado só dentro da seleção.")
            n.setObjectName("Muted")
            lay.addWidget(n)
        bb = QDialogButtonBox()
        ok = bb.addButton("Aplicar", QDialogButtonBox.AcceptRole)
        ok.setObjectName("Primary")
        bb.addButton("Cancelar", QDialogButtonBox.RejectRole)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._preview)
        self._busy = False
        self._again = False
        doc = editor.doc
        self.idx = doc.active
        self.src = doc.current.float()
        h, w = self.src.shape[:2]
        from ..core.hw import profile
        side = min(1400, profile().preview_side)
        self.k = min(1.0, float(side) / max(h, w))
        self.proxy = resize(self.src, w * self.k, h * self.k, "bilinear") if self.k < 1 else self.src
        self._timer.start(10)

    def _set(self, k, v):
        self.params[k] = v
        self._timer.start(120)

    def _toggle_preview(self, on):
        if on:
            self._preview()
        else:
            self.editor.canvas.preview = None
            self.editor.canvas.update()

    def _preview(self):
        if not self.preview_cb.isChecked():
            return
        if self._busy:
            self._again = True
            return
        self._busy = True
        params = dict(self.params)
        proxy, k, src = self.proxy, self.k, self.src
        mask = self.editor.canvas.selection
        h, w = src.shape[:2]

        def work():
            out = effects.run(self.eid, proxy, params, scale=k)
            if k < 1:
                out = resize(out, w, h, "bilinear")
            if mask is not None:
                m = mask[..., None]
                out = out * m + src * (1 - m)
            return np.clip(out * 255 + 0.5, 0, 255).astype(np.uint8)

        def done(px):
            self._busy = False
            if self.isVisible() and self.preview_cb.isChecked():
                self.editor.canvas.preview = (self.idx, px)
                self.editor.canvas.update()
            if self._again:
                self._again = False
                self._preview()
        run_async(self, work, done, on_fail=lambda m: setattr(self, "_busy", False))

    def accept(self):
        params = dict(self.params)
        src, mask, eid = self.src, self.editor.canvas.selection, self.eid
        new_layer = self.new_layer.isChecked()
        editor = self.editor
        name = effects.EFFECTS_BY_ID[eid][1]

        def work():
            out = effects.run(eid, src, params)
            if mask is not None:
                m = mask[..., None]
                out = out * m + src * (1 - m)
            return out

        def done(out):
            editor.canvas.preview = None
            d = editor.doc
            if new_layer:
                d.duplicate_layer()
                d.current.name = name
                L = d.begin_pixel_edit(name)
            else:
                L = d.begin_pixel_edit(name)
            L.set_float(out)
            d.changed()
            editor.main.toast("Efeito “%s” aplicado" % name)
        run_async(editor, work, done, status="Aplicando “%s”…" % name)
        super().accept()

    def reject(self):
        self.editor.canvas.preview = None
        self.editor.canvas.update()
        super().reject()


class RemoveBgDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Remover fundo")
        self.setMinimumWidth(380)
        lay = QVBoxLayout(self)
        t = QLabel("Remover fundo")
        t.setObjectName("H2")
        lay.addWidget(t)
        self.engine_lab = QLabel()
        self.engine_lab.setObjectName("Muted")
        self.engine_lab.setWordWrap(True)
        lay.addWidget(self.engine_lab)
        f = QFormLayout()
        self.quality = QComboBox()
        self.quality.addItem("Automática (conforme o computador)", "auto")
        self.quality.addItem("Máxima precisão", "max")
        self.quality.addItem("Rápida", "fast")
        self.quality.currentIndexChanged.connect(self._lab)
        f.addRow("Precisão", self.quality)
        lay.addLayout(f)
        self.detail = SliderRow("detail", "Refinamento da borda (cabelos, pelos)", 0, 100, 75)
        self.shift = SliderRow("shift", "Ajustar borda (contrair ↔ expandir)", -50, 50, 0)
        self.feather = SliderRow("feather", "Suavizar borda (px)", 0.0, 20.0, 0.0)
        for w in (self.detail, self.shift, self.feather):
            lay.addWidget(w)
        self.decon = QCheckBox("Remover o halo de cor do fundo antigo")
        self.decon.setChecked(True)
        lay.addWidget(self.decon)
        lay.addWidget(QLabel("Resultado"))
        self.out_mask = QRadioButton("Máscara na camada (editável com pincel/borracha)")
        self.out_layer = QRadioButton("Nova camada só com o objeto")
        self.out_apply = QRadioButton("Apagar o fundo definitivamente")
        self.out_mask.setChecked(True)
        for r in (self.out_mask, self.out_layer, self.out_apply):
            lay.addWidget(r)
        bb = QDialogButtonBox()
        ok = bb.addButton("Remover fundo", QDialogButtonBox.AcceptRole)
        ok.setObjectName("Primary")
        bb.addButton("Cancelar", QDialogButtonBox.RejectRole)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self._lab()

    def _lab(self):
        self.engine_lab.setText("Mecanismo: " + segment.model_in_use(self.quality.currentData()) +
                                "\nTudo é processado neste computador, sem internet.")

    def options(self):
        return {"quality": self.quality.currentData(), "detail": self.detail.value() / 100.0,
                "shift": self.shift.value() / 50.0, "feather": float(self.feather.value()),
                "decon": self.decon.isChecked(),
                "output": "mask" if self.out_mask.isChecked() else ("layer" if self.out_layer.isChecked() else "apply")}


class ModelsDialog(QDialog):
    """Gerenciador dos modelos de IA: instalar sem internet (pacote/arquivos) ou baixar."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Modelos de IA")
        self.setMinimumSize(720, 380)
        lay = QVBoxLayout(self)
        t = QLabel("Modelos de IA locais")
        t.setObjectName("H2")
        lay.addWidget(t)
        info = QLabel("Os modelos rodam neste computador, sem internet. Instale pelo pacote “pixellab-ia” "
                      "(Debian/Ubuntu: apt install ./pixellab-ia_*.deb), importe o pacote ou os arquivos .onnx "
                      "aqui (funciona também no FreeBSD), ou baixe pela internet.")
        info.setWordWrap(True)
        info.setObjectName("Muted")
        lay.addWidget(info)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Modelo", "Situação", "Mecanismo", "Licença"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        lay.addWidget(self.table, 1)
        self.bar = QProgressBar()
        self.bar.setVisible(False)
        lay.addWidget(self.bar)
        row = QHBoxLayout()
        imp = QPushButton("Importar (offline)…")
        imp.clicked.connect(self.import_file)
        impd = QPushButton("Importar pasta…")
        impd.clicked.connect(self.import_dir)
        dl = QPushButton("Baixar selecionado")
        dl.clicked.connect(self.download_sel)
        dla = QPushButton("Baixar todos os ausentes")
        dla.clicked.connect(self.download_missing)
        close = QPushButton("Fechar")
        close.clicked.connect(self.accept)
        for b in (imp, impd, dl, dla):
            row.addWidget(b)
        row.addStretch(1)
        row.addWidget(close)
        lay.addLayout(row)
        rt = QLabel("" if engine.have_ort() else
                    "Dica: com o ONNX Runtime instalado (pip install onnxruntime, em x86_64/ARM64) a IA fica mais rápida "
                    "e a remoção de objetos usa o modelo LaMa. Sem ele, tudo funciona pelo OpenCV.")
        rt.setWordWrap(True)
        rt.setObjectName("Muted")
        lay.addWidget(rt)
        self.refresh()

    def refresh(self):
        st = engine.status()
        self.table.setRowCount(len(st))
        for r, (mid, name, inst, usable, eng, lic) in enumerate(st):
            sit = "✔ pronto" if usable else ("instalado" if inst else "ausente")
            for c, v in enumerate((name, sit, eng or "—", lic)):
                it = QTableWidgetItem(v)
                it.setData(Qt.UserRole, mid)
                self.table.setItem(r, c, it)

    def _run(self, fn, *args):
        self.bar.setVisible(True)
        self.bar.setRange(0, 0)
        w = Worker(fn, *args)

        def done(_):
            self.bar.setVisible(False)
            self.refresh()
        w.done.connect(done)
        w.failed.connect(lambda m: (self.bar.setVisible(False), QMessageBox.warning(self, "Modelos", m)))
        self._w = w
        w.start()

    def import_file(self):
        p, _ = QFileDialog.getOpenFileName(self, "Importar modelos", "", "Pacote ou modelo (*.deb *.tar *.tar.xz *.tar.gz *.onnx)")
        if p:
            self._run(engine.import_models, p)

    def import_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Pasta com modelos .onnx")
        if d:
            self._run(engine.import_models, d)

    def download_sel(self):
        it = self.table.currentItem()
        if it:
            self._run(engine.download, it.data(Qt.UserRole))

    def download_missing(self):
        missing = [mid for mid, n, inst, *_r in engine.status() if not inst]

        def work():
            for mid in missing:
                engine.download(mid)
        if missing:
            self._run(work)


class TextRemoveDialog(QDialog):
    """Remover textos e logomarcas: detecta, deixa revisar (como seleção) e preenche."""

    def __init__(self, editor):
        super().__init__(editor)
        from ..core.ai import textremove, inpaint
        self.editor = editor
        self.tr = textremove
        self.info = None
        self.setWindowTitle("Remover textos e logomarcas")
        self.setWindowFlags(self.windowFlags() | Qt.Tool)
        self.setMinimumWidth(380)
        lay = QVBoxLayout(self)
        t = QLabel("Remover textos e logomarcas")
        t.setObjectName("H2")
        lay.addWidget(t)
        how = QLabel("1. Detectar  →  2. Revise a área marcada (Shift soma, Alt subtrai com as ferramentas de seleção)  →  3. Remover")
        how.setWordWrap(True)
        how.setObjectName("Muted")
        lay.addWidget(how)
        f = QFormLayout()
        self.kind = QComboBox()
        self.kind.addItem("Automático (identifica o tipo de imagem)", "auto")
        for k, n in textremove.TYPE_NAMES.items():
            self.kind.addItem(n, k)
        f.addRow("Tipo de imagem", self.kind)
        self.mode = QComboBox()
        self.mode.addItem("Contorno das letras (mais natural)", "glyph")
        self.mode.addItem("Caixa inteira do texto", "box")
        f.addRow("Área", self.mode)
        self.fill = QComboBox()
        self.fill.addItem("Automático por região", "auto_type")
        self.fill.addItem("IA (" + inpaint.method_label("max") + ")", "auto")
        self.fill.addItem("Fundo liso (suave)", "telea")
        self.fill.addItem("Inteligente: liso × texturizado", "smart")
        f.addRow("Preenchimento", self.fill)
        lay.addLayout(f)
        self.sens = SliderRow("sens", "Sensibilidade", 0, 100, 50)
        self.expand = SliderRow("expand", "Margem extra (px)", 0, 12, 3)
        lay.addWidget(self.sens)
        lay.addWidget(self.expand)
        self.logos = QCheckBox("Detectar símbolos de logomarcas junto aos textos")
        self.logos.setChecked(True)
        self.corners = QCheckBox("Procurar logos isolados nos cantos")
        self.corners.setChecked(True)
        self.passes = QCheckBox("Segunda passada para apagar restos")
        self.passes.setChecked(True)
        for w in (self.logos, self.corners, self.passes):
            lay.addWidget(w)
        self.status = QLabel("Ainda não detectado.")
        self.status.setObjectName("Muted")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        if not textremove.available():
            warn = QLabel("O modelo de detecção de textos não está instalado: só logos e áreas selecionadas serão "
                          "removidos. Instale pelo pacote pixellab-ia ou em “Gerenciar modelos de IA”.")
            warn.setWordWrap(True)
            lay.addWidget(warn)
        row = QHBoxLayout()
        self.det_btn = QPushButton("Detectar")
        self.det_btn.clicked.connect(self.detect)
        self.rm_btn = QPushButton("Remover")
        self.rm_btn.setObjectName("Primary")
        self.rm_btn.clicked.connect(self.remove)
        close = QPushButton("Fechar")
        close.clicked.connect(self.close)
        row.addWidget(self.det_btn)
        row.addWidget(self.rm_btn, 1)
        row.addWidget(close)
        lay.addLayout(row)
        QTimer.singleShot(50, self.detect)

    def detect(self):
        d = self.editor.doc
        if d is None:
            return
        src = d.flatten()
        extra = self.editor.canvas.selection
        opts = dict(kind=self.kind.currentData(), sensitivity=self.sens.value(), logos=self.logos.isChecked(),
                    corners=self.corners.isChecked(), mode=self.mode.currentData(), expand=self.expand.value())
        self.det_btn.setEnabled(False)
        self.status.setText("Detectando…")

        def done(res):
            m, info = res
            self.info = info
            self.det_btn.setEnabled(True)
            if extra is not None:
                m = np.maximum(m, extra)
            self.editor.canvas.set_selection(m if (m > 0.5).any() else None)
            self.status.setText("Tipo: %s · %d texto(s) · %.1f%% da imagem marcada. Ajuste a seleção se quiser e clique em Remover."
                                % (info["kind_name"], info["texts"], info["coverage"] * 100))

        def fail(msg):
            self.det_btn.setEnabled(True)
            self.status.setText("Erro: " + msg)
        run_async(self, self.tr.detect, done, src, on_fail=fail, **opts)

    def remove(self):
        d = self.editor.doc
        mask = self.editor.canvas.selection
        if d is None or mask is None:
            self.status.setText("Nada marcado para remover.")
            return
        src = d.current.float()
        info = dict(self.info or {"kind": "photo", "fill": "auto"})
        fill = self.fill.currentData()
        fill = info.get("fill", "auto") if fill == "auto_type" else fill
        passes = 2 if self.passes.isChecked() else 1
        sens = self.sens.value()

        def work():
            return self.tr.remove(src, mask, info, fill=fill, passes=passes, sensitivity=sens, mode=self.mode.currentData())

        def done(res):
            out, total, inf = res
            L = d.begin_pixel_edit("Remover textos e logomarcas")
            L.set_float(out)
            d.changed()
            self.editor.canvas.set_selection(None)
            self.status.setText("Removido. Use Desfazer (Ctrl+Z) para voltar.")
            self.editor.main.toast("Textos e logomarcas removidos")
        run_async(self.editor, work, done, status="Removendo textos e logomarcas…")


class VectorizeDialog(QDialog):
    """Vetorizar: converte a imagem em SVG, com pré-visualização ao vivo."""

    def __init__(self, parent, get_image, on_layer=None, name="imagem"):
        super().__init__(parent)
        from ..core import vectorize
        self.vec = vectorize
        self.get_image = get_image
        self.on_layer = on_layer
        self.name = name
        self.result = None
        self.setWindowTitle("Vetorizar (SVG)")
        self.setMinimumWidth(420)
        lay = QVBoxLayout(self)
        t = QLabel("Vetorizar imagem")
        t.setObjectName("H2")
        lay.addWidget(t)
        f = QFormLayout()
        self.mode = QComboBox()
        self.mode.addItem("Cores (foto ou ilustração)", "color")
        self.mode.addItem("Pôster (poucas cores, formas simples)", "poster")
        self.mode.addItem("Preto e branco (logotipos, desenhos)", "bw")
        self.mode.currentIndexChanged.connect(self._changed)
        f.addRow("Modo", self.mode)
        lay.addLayout(f)
        self.colors = SliderRow("colors", "Cores", 2, 64, 24)
        self.detail = SliderRow("detail", "Detalhe", 0, 100, 60)
        for w in (self.colors, self.detail):
            w.valueChanged.connect(self._changed)
            lay.addWidget(w)
        self.smooth = QCheckBox("Curvas suaves (Bézier)")
        self.smooth.setChecked(True)
        lay.addWidget(self.smooth)
        from .common import ImageView
        self.view = ImageView()
        self.view.setMinimumHeight(260)
        lay.addWidget(self.view, 1)
        self.stats = QLabel("")
        self.stats.setObjectName("Muted")
        lay.addWidget(self.stats)
        row = QHBoxLayout()
        exp = QPushButton("Exportar SVG…")
        exp.setObjectName("Primary")
        exp.clicked.connect(self.export)
        row.addWidget(exp)
        if on_layer:
            nl = QPushButton("Nova camada vetorizada")
            nl.clicked.connect(self.to_layer)
            row.addWidget(nl)
        close = QPushButton("Fechar")
        close.clicked.connect(self.accept)
        row.addWidget(close)
        lay.addLayout(row)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.preview)
        self._busy = False
        self._timer.start(30)

    def _changed(self, *a):
        self._timer.start(250)

    def params(self):
        return dict(mode=self.mode.currentData(), colors=self.colors.value(), detail=self.detail.value())

    def preview(self):
        if self._busy:
            self._timer.start(200)
            return
        self._busy = True
        arr = self.get_image()
        h, w = arr.shape[:2]
        k = min(1.0, 900.0 / max(h, w))
        proxy = resize(arr, w * k, h * k, "lanczos") if k < 1 else arr
        p = self.params()

        def work():
            r = self.vec.vectorize(proxy, **p)
            return r, r.rasterize(1.0), len(r.to_svg(self.smooth.isChecked()))

        def done(res):
            self._busy = False
            r, ras, size = res
            self.view.set_image(ras.astype(np.float32) / 255.0, keep_view=False)
            self.stats.setText("%d formas · SVG ≈ %d KB (na pré-visualização)" % (r.shape_count, size // 1024))
        run_async(self, work, done, on_fail=lambda m: setattr(self, "_busy", False))

    def export(self):
        import os
        path, _ = QFileDialog.getSaveFileName(self, "Exportar SVG", self.name + ".svg", "SVG (*.svg)")
        if not path:
            return
        if not path.lower().endswith(".svg"):
            path += ".svg"
        arr, p, smooth = self.get_image(), self.params(), self.smooth.isChecked()

        def work():
            svg = self.vec.vectorize(arr, **p).to_svg(smooth)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(svg)
            return len(svg)

        def done(n):
            win = self.parent().window()
            if hasattr(win, "toast"):
                win.toast("SVG exportado (%d KB): %s" % (n // 1024, os.path.basename(path)))
        run_async(self.parent(), work, done, status="Vetorizando…")

    def to_layer(self):
        arr, p = self.get_image(), self.params()

        def work():
            return self.vec.vectorize(arr, **p).rasterize(1.0).astype(np.float32) / 255.0
        run_async(self.parent(), work, self.on_layer, status="Vetorizando…")
        self.accept()
