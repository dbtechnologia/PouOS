"""Modo Editor: edição em camadas com ferramentas, seleções, efeitos e IA local."""
import os

import numpy as np
from PIL import Image
from PyQt5.QtCore import Qt, QTimer, QSize, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QIcon, QPixmap, QKeySequence, QImage
from PyQt5.QtWidgets import (QWidget, QHBoxLayout, QVBoxLayout, QToolButton, QButtonGroup,
                             QLabel, QSpinBox, QSlider, QComboBox, QCheckBox, QPushButton,
                             QListWidget, QListWidgetItem, QTabWidget, QTabBar, QFileDialog,
                             QMessageBox, QColorDialog, QDialog, QDialogButtonBox, QFormLayout,
                             QFontComboBox, QPlainTextEdit, QMenu, QAction, QApplication,
                             QScrollArea, QGridLayout, QFrame, QSplitter, QStackedWidget,
                             QAbstractItemView, QInputDialog)

from ..core import smart, effects
from ..core import adjustments as A
from ..core.document import Document
from ..core.imaging import BLEND_MODES, load_image, save_image, np_to_pil, pil_to_np, qimage_to_np
from . import theme
from .canvas import Canvas, np_qimage
from .common import AdjustmentPanel, run_async, tool_button, section_label, np_to_pixmap
from .widgets import Splitter, FlowBar, ResponsiveTabs, ToolGrid
from .dialogs import EffectDialog, RemoveBgDialog, ModelsDialog, TextRemoveDialog, VectorizeDialog
from ..core.ai import segment as ai_segment, upscale as ai_upscale, inpaint as ai_inpaint

TOOLS = [
    ("move", "move", "Mover camada (V)", "V"),
    ("rect_sel", "rect_sel", "Seleção retangular (M)", "M"),
    ("ellipse_sel", "ellipse_sel", "Seleção elíptica", ""),
    ("lasso", "lasso", "Laço (L)", "L"),
    ("wand", "wand", "Varinha mágica — seleciona cores parecidas (W)", "W"),
    ("crop", "crop", "Recortar (C)", "C"),
    ("brush", "brush", "Pincel (B)", "B"),
    ("eraser", "eraser", "Borracha (E)", "E"),
    ("heal", "heal", "Reparar — pinte sobre o que quer remover (J)", "J"),
    ("fill", "fill", "Balde de tinta (G)", "G"),
    ("gradient", "gradient", "Gradiente", ""),
    ("shape", "shape", "Formas (U)", "U"),
    ("text", "text", "Texto (T)", "T"),
    ("picker", "picker", "Conta-gotas (I)", "I"),
    ("hand", "hand", "Mão — mover a visualização (H)", "H"),
]


class ColorButton(QToolButton):
    colorChanged = pyqtSignal(QColor)

    def __init__(self, color, tip, parent=None):
        super().__init__(parent)
        self.color = QColor(color)
        self.setToolTip(tip)
        self.setFixedSize(30, 30)
        self.clicked.connect(self.choose)
        self._paint()

    def _paint(self):
        self.setStyleSheet("QToolButton { background: %s; border: 2px solid %s; border-radius: 8px; }"
                           % (self.color.name(QColor.HexArgb), theme.colors()["border"]))

    def set_color(self, c):
        self.color = QColor(c)
        self._paint()

    def choose(self):
        c = QColorDialog.getColor(self.color, self, "Escolher cor", QColorDialog.ShowAlphaChannel)
        if c.isValid():
            self.set_color(c)
            self.colorChanged.emit(c)


class NewDocDialog(QDialog):
    SIZES = [("Personalizado", None), ("Full HD 1920×1080", (1920, 1080)), ("4K 3840×2160", (3840, 2160)),
             ("Instagram quadrado 1080×1080", (1080, 1080)), ("Instagram story 1080×1920", (1080, 1920)),
             ("A4 300 dpi 2480×3508", (2480, 3508)), ("Ícone 1024×1024", (1024, 1024)),
             ("Banner 1500×500", (1500, 500)), ("Cartão de visita 1050×600", (1050, 600))]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Novo documento")
        f = QFormLayout(self)
        self.preset = QComboBox()
        for n, s in self.SIZES:
            self.preset.addItem(n, s)
        self.preset.currentIndexChanged.connect(self._pre)
        self.w = QSpinBox()
        self.w.setRange(1, 20000)
        self.w.setValue(1600)
        self.h = QSpinBox()
        self.h.setRange(1, 20000)
        self.h.setValue(1000)
        self.bg = QComboBox()
        self.bg.addItems(["Branco", "Transparente", "Preto", "Cor de destaque"])
        f.addRow("Modelo", self.preset)
        f.addRow("Largura (px)", self.w)
        f.addRow("Altura (px)", self.h)
        f.addRow("Fundo", self.bg)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Criar")
        bb.button(QDialogButtonBox.Cancel).setText("Cancelar")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)

    def _pre(self):
        s = self.preset.currentData()
        if s:
            self.w.setValue(s[0])
            self.h.setValue(s[1])

    def background(self):
        return [(255, 255, 255, 255), (0, 0, 0, 0), (0, 0, 0, 255), (124, 92, 255, 255)][self.bg.currentIndex()]


class TextDialog(QDialog):
    def __init__(self, color, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Adicionar texto")
        f = QFormLayout(self)
        self.text = QPlainTextEdit()
        self.text.setPlaceholderText("Digite o texto…")
        self.text.setMinimumHeight(90)
        self.font = QFontComboBox()
        self.size = QSpinBox()
        self.size.setRange(4, 800)
        self.size.setValue(64)
        self.bold = QCheckBox("Negrito")
        self.italic = QCheckBox("Itálico")
        self.color = ColorButton(color, "Cor do texto")
        st = QHBoxLayout()
        st.addWidget(self.bold)
        st.addWidget(self.italic)
        st.addWidget(self.color)
        st.addStretch(1)
        f.addRow(self.text)
        f.addRow("Fonte", self.font)
        f.addRow("Tamanho", self.size)
        f.addRow("Estilo", st)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Inserir")
        bb.button(QDialogButtonBox.Cancel).setText("Cancelar")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)

    def qfont(self):
        fo = QFont(self.font.currentFont())
        fo.setPixelSize(self.size.value())
        fo.setBold(self.bold.isChecked())
        fo.setItalic(self.italic.isChecked())
        return fo


class SizeDialog(QDialog):
    def __init__(self, title, w, h, parent=None, anchor=False):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.ratio = w / float(h)
        f = QFormLayout(self)
        self.w = QSpinBox()
        self.w.setRange(1, 30000)
        self.w.setValue(w)
        self.h = QSpinBox()
        self.h.setRange(1, 30000)
        self.h.setValue(h)
        self.keep = QCheckBox("Manter proporção")
        self.keep.setChecked(not anchor)
        self.w.valueChanged.connect(lambda v: self._sync("w"))
        self.h.valueChanged.connect(lambda v: self._sync("h"))
        f.addRow("Largura", self.w)
        f.addRow("Altura", self.h)
        f.addRow(self.keep)
        self.pct = QComboBox()
        self.pct.addItems(["—", "25%", "50%", "75%", "150%", "200%"])
        self.pct.currentTextChanged.connect(self._pct)
        self._w0, self._h0 = w, h
        f.addRow("Rápido", self.pct)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)
        self._lock = False

    def _pct(self, t):
        if t.endswith("%"):
            k = int(t[:-1]) / 100.0
            self._lock = True
            self.w.setValue(int(self._w0 * k))
            self.h.setValue(int(self._h0 * k))
            self._lock = False

    def _sync(self, which):
        if self._lock or not self.keep.isChecked():
            return
        self._lock = True
        if which == "w":
            self.h.setValue(max(1, int(round(self.w.value() / self.ratio))))
        else:
            self.w.setValue(max(1, int(round(self.h.value() * self.ratio))))
        self._lock = False


class ExportDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Exportar")
        self.setMinimumWidth(460)
        from ..core import formats
        f = QFormLayout(self)
        self.fmt = QComboBox()
        self._fmts = formats.export_formats()
        for fid, desc, ext, b16, alpha in self._fmts:
            self.fmt.addItem(desc, fid)
        self.q = QSpinBox()
        self.q.setRange(10, 100)
        self.q.setValue(92)
        self.q.setSuffix(" %")
        self.q.setToolTip("JPEG, WebP, AVIF, JPEG 2000. Em WebP, 100 = sem perdas.")
        self.scale = QComboBox()
        self.scale.addItems(["100%", "50%", "200%", "25%"])
        self.bits16 = QCheckBox("16 bits por canal")
        self.bits16.setToolTip("Para gráficas e outros editores (PNG e TIFF)")
        self.meta = QCheckBox("Manter metadados da foto (EXIF)")
        self.meta.setChecked(True)
        self.note = QLabel()
        self.note.setWordWrap(True)
        self.note.setStyleSheet("color: palette(mid);")
        f.addRow("Formato", self.fmt)
        f.addRow("Qualidade", self.q)
        f.addRow("Escala", self.scale)
        f.addRow("", self.bits16)
        f.addRow("", self.meta)
        f.addRow(self.note)
        self.fmt.currentIndexChanged.connect(self._update)
        self._update()
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Exportar…")
        bb.button(QDialogButtonBox.Cancel).setText("Cancelar")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)

    def ext(self):
        return self._fmts[self.fmt.currentIndex()][2]

    def _update(self):
        fid, desc, ext, b16, alpha = self._fmts[self.fmt.currentIndex()]
        self.bits16.setEnabled(b16)
        if not b16:
            self.bits16.setChecked(False)
        self.q.setEnabled(ext in ("jpg", "webp", "avif", "heic", "jp2", "pdf"))
        self.meta.setEnabled(ext in ("jpg", "webp", "tif", "png"))
        notes = {"psd": "Mantém camadas, nomes, opacidade, modos de mesclagem e visibilidade (máscaras são aplicadas).",
                 "ora": "Mantém camadas: abre no GIMP, Krita e MyPaint.",
                 "svg": "A imagem é vetorizada. Para controlar cores e detalhes use Imagem ▸ Vetorizar.",
                 "jpg": "Sem transparência: áreas transparentes ficam brancas.",
                 "pdf": "Página no tamanho da imagem, 300 dpi."}
        txt = notes.get(ext, "" if alpha else "Este formato não guarda transparência.")
        self.note.setText(txt)
        self.note.setVisible(bool(txt))
        self.note.setMinimumHeight(self.note.heightForWidth(max(300, self.width() - 24)) if txt else 0)
        self.adjustSize()


class LayersPanel(QWidget):
    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        row = QHBoxLayout()
        row.addWidget(QLabel("Opacidade"))
        self.op = QSlider(Qt.Horizontal)
        self.op.setRange(0, 100)
        self.op.sliderReleased.connect(self._opacity)
        self.op_lab = QLabel("100%")
        self.op.valueChanged.connect(lambda v: self.op_lab.setText("%d%%" % v))
        row.addWidget(self.op, 1)
        row.addWidget(self.op_lab)
        lay.addLayout(row)
        self.blend = QComboBox()
        for k, n in BLEND_MODES:
            self.blend.addItem(n, k)
        self.blend.activated.connect(self._blend)
        lay.addWidget(self.blend)
        self.list = QListWidget()
        self.list.setIconSize(QSize(48, 36))
        self.list.setSpacing(1)
        self.list.currentRowChanged.connect(self._select)
        self.list.itemChanged.connect(self._item_changed)
        self.list.itemDoubleClicked.connect(self._rename)
        lay.addWidget(self.list, 1)
        btns = QHBoxLayout()
        for ic, tip, fn in (("plus", "Nova camada", lambda: self.doc().add_layer()),
                            ("copy", "Duplicar camada", lambda: self.doc().duplicate_layer()),
                            ("up", "Subir", lambda: self.doc().move_layer(1)),
                            ("down", "Descer", lambda: self.doc().move_layer(-1)),
                            ("merge", "Mesclar com a de baixo", lambda: self.doc().merge_down()),
                            ("trash", "Excluir camada", lambda: self.doc().delete_layer())):
            b = tool_button(ic, tip, size=18)
            b.clicked.connect(lambda _=False, f=fn: self.doc() and f())
            btns.addWidget(b)
        lay.addLayout(btns)
        mrow = QHBoxLayout()
        self.mask_btn = QPushButton("Máscara")
        mm = QMenu(self)
        mm.addAction("Adicionar máscara (da seleção, se houver)", self.editor.mask_add)
        mm.addAction("Inverter máscara", lambda: self.doc() and self.doc().invert_mask())
        mm.addAction("Aplicar máscara (tornar definitivo)", lambda: self.doc() and self.doc().apply_mask())
        mm.addAction("Excluir máscara", lambda: self.doc() and self.doc().delete_mask())
        mm.addAction("Selecionar a partir da máscara", self.editor.mask_to_selection)
        self.mask_btn.setMenu(mm)
        self.mask_edit = QPushButton("Editar máscara")
        self.mask_edit.setCheckable(True)
        self.mask_edit.setToolTip("Pincel esconde, borracha revela (refine recortes)")
        self.mask_edit.toggled.connect(self.editor.set_mask_edit)
        mrow.addWidget(self.mask_btn)
        mrow.addWidget(self.mask_edit, 1)
        lay.addLayout(mrow)
        lay.addWidget(section_label("Histórico"))
        self.hist = QListWidget()
        self.hist.setMaximumHeight(130)
        lay.addWidget(self.hist)
        self._block = False

    def doc(self):
        return self.editor.doc

    def refresh(self):
        d = self.doc()
        self._block = True
        self.list.clear()
        self.hist.clear()
        if d:
            for i in reversed(range(len(d.layers))):
                L = d.layers[i]
                im = Image.fromarray(L.pixels, "RGBA")
                im.thumbnail((96, 72))
                bg = Image.new("RGBA", im.size, (200, 200, 205, 255))
                bg.alpha_composite(im)
                arr = np.asarray(bg, np.float32) / 255.0
                it = QListWidgetItem(QIcon(np_to_pixmap(arr)), L.name + ("  [máscara]" if L.mask is not None else "") + ("  🔒" if L.locked else ""))
                it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
                it.setCheckState(Qt.Checked if L.visible else Qt.Unchecked)
                it.setData(Qt.UserRole, i)
                self.list.addItem(it)
            self.list.setCurrentRow(len(d.layers) - 1 - d.active)
            L = d.current
            self.op.setValue(int(L.opacity * 100))
            self.blend.setCurrentIndex(max(0, [k for k, _ in BLEND_MODES].index(L.blend) if L.blend in [k for k, _ in BLEND_MODES] else 0))
            self.mask_edit.blockSignals(True)
            self.mask_edit.setChecked(self.editor.canvas.edit_mask and L.mask is not None)
            self.mask_edit.blockSignals(False)
            for lab in d.history_labels()[-30:]:
                self.hist.addItem(lab)
            self.hist.addItem("● Estado atual")
            self.hist.scrollToBottom()
        self._block = False

    def _select(self, row):
        if self._block or row < 0 or not self.doc():
            return
        d = self.doc()
        d.active = len(d.layers) - 1 - row
        L = d.current
        self._block = True
        self.op.setValue(int(L.opacity * 100))
        keys = [k for k, _ in BLEND_MODES]
        self.blend.setCurrentIndex(keys.index(L.blend) if L.blend in keys else 0)
        self._block = False
        self.editor.on_layer_selected()

    def _item_changed(self, it):
        if self._block:
            return
        i = it.data(Qt.UserRole)
        vis = it.checkState() == Qt.Checked
        if self.doc().layers[i].visible != vis:
            self.doc().set_layer_prop(i, visible=vis)

    def _rename(self, it):
        i = it.data(Qt.UserRole)
        name, ok = QInputDialog.getText(self, "Renomear camada", "Nome:", text=self.doc().layers[i].name)
        if ok and name.strip():
            self.doc().set_layer_prop(i, name=name.strip())

    def _opacity(self):
        if self.doc():
            self.doc().set_layer_prop(self.doc().active, opacity=self.op.value() / 100.0)

    def _blend(self):
        if self.doc() and not self._block:
            self.doc().set_layer_prop(self.doc().active, blend=self.blend.currentData())


class SmartPanel(QWidget):
    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(8, 8, 8, 8)
        lab = QLabel("IA que roda neste computador, sem internet.")
        lab.setWordWrap(True)
        lab.setObjectName("Muted")
        lay.addWidget(lab)
        items = [
            ("magic", "Aprimorar automaticamente", "Corrige luz, cor e nitidez em um clique", editor.smart_enhance),
            ("subject", "Remover fundo…", "Recorte por IA com refinamento de fios e cabelos", editor.smart_remove_bg),
            ("subject", "Selecionar objeto", "Cria uma seleção precisa do objeto principal", editor.smart_select_subject),
            ("heal", "Remover objetos", "Selecione (ou pinte com o Reparar) e apague sem deixar marcas", editor.smart_repair_selection),
            ("text", "Remover textos e logomarcas…", "Detecta textos e símbolos e preenche de forma natural", editor.smart_remove_text),
            ("pen", "Vetorizar (SVG)…", "Converte a imagem em vetor com curvas", editor.smart_vectorize),
            ("brush", "Desfocar o fundo (retrato)", "Desfoque de lente atrás do objeto principal", editor.smart_blur_background),
            ("zoom", "Super resolução 2×", "Amplia com IA preservando detalhes", lambda: editor.smart_superres(2)),
            ("zoom", "Super resolução 4×", "Amplia 4× com IA", lambda: editor.smart_superres(4)),
            ("brush", "Reduzir ruído", "Médias não locais: tira o granulado e mantém o detalhe", editor.smart_denoise),
            ("rotate", "Endireitar horizonte", "Detecta e corrige a inclinação", editor.smart_straighten),
            ("palette", "Extrair paleta de cores", "Mostra as cores dominantes da imagem", editor.smart_palette),
        ]
        for ic, title, tip, fn in items:
            b = QPushButton("  " + title)
            b.setIcon(theme.icon(ic, 18))
            b.setToolTip(tip)
            b.setStyleSheet("text-align: left; padding: 8px;")
            b.clicked.connect(fn)
            lay.addWidget(b)
        lay.addWidget(section_label("Paleta"))
        self.swatches = QHBoxLayout()
        lay.addLayout(self.swatches)
        lay.addWidget(section_label("Mecanismos em uso"))
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setObjectName("Muted")
        lay.addWidget(self.status)
        mb = QPushButton("Gerenciar modelos de IA…")
        mb.clicked.connect(lambda: (ModelsDialog(self).exec_(), self.refresh_status()))
        lay.addWidget(mb)
        lay.addStretch(1)
        sc.setWidget(inner)
        outer.addWidget(sc)
        self.refresh_status()

    def refresh_status(self):
        self.status.setText("Recorte: %s\nRemover objetos: %s\nAmpliação: %s" % (
            ai_segment.model_in_use(), ai_inpaint.method_label(), ai_upscale.model_in_use()))

    def show_palette(self, cols):
        while self.swatches.count():
            w = self.swatches.takeAt(0).widget()
            if w:
                w.deleteLater()
        for r, g, b, wgt in cols:
            c = QColor.fromRgbF(r, g, b)
            btn = QToolButton()
            btn.setFixedSize(34, 34)
            btn.setToolTip("%s  (%d%%) — clique para usar" % (c.name(), wgt * 100))
            btn.setStyleSheet("background: %s; border-radius: 8px; border: 1px solid rgba(0,0,0,50);" % c.name())
            btn.clicked.connect(lambda _=False, c=c: self.editor.set_fg(c))
            self.swatches.addWidget(btn)


class EffectsPanel(QWidget):
    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lab = QLabel("Clique em um efeito para ajustar e ver o resultado ao vivo (na camada atual ou só na seleção).")
        lab.setWordWrap(True)
        lab.setObjectName("Muted")
        lay.addWidget(lab)
        self.list = QListWidget()
        cat = None
        for eid, name, c, fn, _params in effects.EFFECTS:
            if c != cat:
                h = QListWidgetItem(c.upper())
                h.setFlags(Qt.NoItemFlags)
                f = h.font()
                f.setBold(True)
                f.setPointSize(8)
                h.setFont(f)
                self.list.addItem(h)
                cat = c
            it = QListWidgetItem("   " + name)
            it.setData(Qt.UserRole, eid)
            self.list.addItem(it)
        self.list.itemClicked.connect(self._apply)
        lay.addWidget(self.list, 1)

    def _apply(self, it):
        eid = it.data(Qt.UserRole)
        if eid:
            self.editor.open_effect(eid)


class EditorMode(QWidget):
    title = "Editor"
    sendToBoard = pyqtSignal(object)

    def __init__(self, main):
        super().__init__()
        self.main = main
        self.docs = []
        self.views = {}
        self.doc = None
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.split = Splitter("editor")
        lay.addWidget(self.split)

        # ---- caixa de ferramentas (reorganiza as colunas conforme a largura)
        tb = QFrame()
        tb.setObjectName("SideL")
        tb.setMinimumWidth(46)
        tbl = QVBoxLayout(tb)
        tbl.setContentsMargins(4, 6, 4, 6)
        tbl.setSpacing(4)
        self.tool_grid = ToolGrid(36)
        self.tool_group = QButtonGroup(self)
        self.tool_buttons = {}
        for tid, ic, tip, key in TOOLS:
            b = tool_button(ic, tip, True, 20)
            b.setFixedSize(36, 36)
            b.clicked.connect(lambda _=False, t=tid: self.set_tool(t))
            self.tool_group.addButton(b)
            self.tool_buttons[tid] = b
            self.tool_grid.add(b)
        tsc = QScrollArea()
        tsc.setWidgetResizable(True)
        tsc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        tsc.setWidget(self.tool_grid)
        tbl.addWidget(tsc, 1)
        colors = QWidget()
        cl = QHBoxLayout(colors)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(2)
        self.fg_btn = ColorButton("#7c5cff", "Cor principal")
        self.bg_btn = ColorButton("#ffffff", "Cor secundária")
        self.fg_btn.colorChanged.connect(lambda c: setattr(self.canvas, "fg", c))
        self.bg_btn.colorChanged.connect(lambda c: setattr(self.canvas, "bg", c))
        cl.addWidget(self.fg_btn)
        cl.addWidget(self.bg_btn)
        tbl.addWidget(colors, 0, Qt.AlignHCenter)
        sw = QToolButton()
        sw.setText("⇄")
        sw.setToolTip("Trocar cores (X)")
        sw.clicked.connect(self.swap_colors)
        tbl.addWidget(sw, 0, Qt.AlignHCenter)
        self.split.addWidget(tb)

        # ---- centro
        center = QWidget()
        cv = QVBoxLayout(center)
        cv.setContentsMargins(0, 0, 0, 0)
        cv.setSpacing(0)
        self.options = FlowBar()
        self.opt_lay = self.options.flow
        cv.addWidget(self.options)
        self.tabs = QTabBar()
        self.tabs.setTabsClosable(True)
        self.tabs.setDocumentMode(True)
        self.tabs.setExpanding(False)
        self.tabs.setMovable(True)
        self.tabs.setElideMode(Qt.ElideMiddle)
        self.tabs.setUsesScrollButtons(True)
        self.tabs.currentChanged.connect(self._tab_changed)
        self.tabs.tabCloseRequested.connect(self.close_doc)
        self.tabs.tabMoved.connect(self._tab_moved)
        cv.addWidget(self.tabs)
        self.canvas = Canvas()
        self.canvas.colorPicked.connect(self.fg_btn.set_color)
        self.canvas.status.connect(lambda s: self.main.statusBar().showMessage(s))
        self.canvas.requestText.connect(self._text_at)
        self.canvas.cropPending.connect(self._crop_pending)
        self.canvas.heal_requested = self._heal
        cv.addWidget(self.canvas, 1)
        self.split.addWidget(center)

        # ---- lateral direita (arraste a divisória para mudar a largura)
        side = QFrame()
        side.setObjectName("Side")
        side.setMinimumWidth(200)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 0, 0, 0)
        self.side_tabs = ResponsiveTabs()
        self.layers = LayersPanel(self)
        self.adjust = AdjustmentPanel(show_presets=True)
        adj_wrap = QWidget()
        al = QVBoxLayout(adj_wrap)
        al.setContentsMargins(6, 6, 6, 6)
        al.addWidget(self.adjust, 1)
        row = QHBoxLayout()
        self.adj_apply = QPushButton("Aplicar à camada")
        self.adj_apply.setObjectName("Primary")
        self.adj_apply.clicked.connect(self.commit_adjust)
        self.adj_cancel = QPushButton("Descartar")
        self.adj_cancel.clicked.connect(self.cancel_adjust)
        row.addWidget(self.adj_cancel)
        row.addWidget(self.adj_apply, 1)
        al.addLayout(row)
        self.adjust.changed.connect(self._adjust_changed)
        self.adjust.autoRequested.connect(self._adjust_auto)
        self.effects_panel = EffectsPanel(self)
        self.smart = SmartPanel(self)
        self.side_tabs.addTab(self.layers, theme.icon("layers", 16), "Camadas")
        self.side_tabs.addTab(adj_wrap, theme.icon("settings", 16), "Ajustes")
        self.side_tabs.addTab(self.effects_panel, theme.icon("star", 16), "Efeitos")
        self.side_tabs.addTab(self.smart, theme.icon("magic", 16), "IA")
        sl.addWidget(self.side_tabs)
        self.split.addWidget(side)
        self.split.setStretchFactor(1, 1)
        self.split.restore([92, 1000, 350])

        self._adj_timer = QTimer(self)
        self._adj_timer.setSingleShot(True)
        self._adj_timer.timeout.connect(self._run_adjust_preview)
        self._adj_params = None
        self._adj_worker = None
        self._adj_pending = False

        self.set_tool("brush")
        self.new_doc(Document(1600, 1000), "Sem título")

    # ------------------------------------------------------------ documentos
    def new_doc(self, doc, name=None):
        doc.listeners.append(self._doc_changed)
        self.docs.append(doc)
        name = name or (os.path.basename(doc.path) if doc.path else "Sem título")
        self.tabs.blockSignals(True)
        i = self.tabs.addTab(name)
        self.tabs.blockSignals(False)
        self.tabs.setCurrentIndex(i)
        self._tab_changed(i)

    def _tab_moved(self, a, b):
        self.docs.insert(b, self.docs.pop(a))

    def _tab_changed(self, i):
        if self.doc is not None and self.doc in self.docs:
            self.views[id(self.doc)] = self.canvas.view_state()
        if 0 <= i < len(self.docs):
            self.cancel_adjust(silent=True)
            self.doc = self.docs[i]
            self.canvas.set_doc(self.doc, self.views.get(id(self.doc)))
            self.layers.refresh()

    def close_doc(self, i):
        d = self.docs[i]
        if d.dirty:
            r = QMessageBox.question(self, "Fechar", "Descartar as alterações não salvas de “%s”?" % self.tabs.tabText(i),
                                     QMessageBox.Discard | QMessageBox.Cancel)
            if r != QMessageBox.Discard:
                return
        self.docs.pop(i)
        self.tabs.removeTab(i)
        if not self.docs:
            self.doc = None
            self.canvas.set_doc(None)
            self.layers.refresh()

    def _doc_changed(self):
        self.canvas.refresh()
        self.layers.refresh()
        i = self.docs.index(self.doc) if self.doc in self.docs else -1
        if i >= 0:
            t = self.tabs.tabText(i)
            if self.doc.dirty and not t.endswith(" •"):
                self.tabs.setTabText(i, t + " •")
            elif not self.doc.dirty and t.endswith(" •"):
                self.tabs.setTabText(i, t[:-2])

    def has_unsaved(self):
        return any(d.dirty for d in self.docs)

    # ------------------------------------------------------------ ferramentas
    def set_tool(self, t):
        self.canvas.set_tool(t)
        self.tool_buttons[t].setChecked(True)
        self._build_options(t)

    def set_fg(self, c):
        self.canvas.fg = QColor(c)
        self.fg_btn.set_color(c)

    def swap_colors(self):
        a, b = self.canvas.fg, self.canvas.bg
        self.canvas.fg, self.canvas.bg = b, a
        self.fg_btn.set_color(b)
        self.bg_btn.set_color(a)

    def _clear_options(self):
        while self.opt_lay.count():
            it = self.opt_lay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

    def _opt_spin(self, label, key, lo, hi, suffix=""):
        self.opt_lay.addWidget(QLabel(label))
        s = QSpinBox()
        s.setRange(lo, hi)
        s.setValue(int(self.canvas.opts[key]))
        s.setSuffix(suffix)
        s.valueChanged.connect(lambda v: self.canvas.opts.__setitem__(key, v))
        self.opt_lay.addWidget(s)
        return s

    def _build_options(self, t):
        self._clear_options()
        names = {k: tip.split(" (")[0].split(" —")[0] for k, _i, tip, _k in TOOLS}
        lab = QLabel(names.get(t, ""))
        lab.setObjectName("H2")
        self.opt_lay.addWidget(lab)
        self.opt_lay.addSpacing(16)
        o = self.canvas.opts
        if t in ("brush", "eraser", "heal"):
            self._opt_spin("Tamanho", "size", 1, 1000, " px")
            if t != "heal":
                self._opt_spin("Opacidade", "opacity", 1, 100, "%")
                self._opt_spin("Dureza", "hardness", 0, 100, "%")
            hint = QLabel("  [ e ] mudam o tamanho")
            hint.setObjectName("Muted")
            self.opt_lay.addWidget(hint)
        elif t in ("wand", "fill"):
            self._opt_spin("Tolerância", "tolerance", 0, 100, "%")
            cb = QCheckBox("Contíguo")
            cb.setChecked(o["contiguous"])
            cb.toggled.connect(lambda v: o.__setitem__("contiguous", v))
            self.opt_lay.addWidget(cb)
            if t == "fill":
                self._opt_spin("Opacidade", "opacity", 1, 100, "%")
        elif t in ("rect_sel", "ellipse_sel", "lasso"):
            h = QLabel("Shift: adicionar   •   Alt: subtrair   •   Ctrl+D: desmarcar   •   Ctrl+I: inverter")
            h.setObjectName("Muted")
            self.opt_lay.addWidget(h)
        elif t == "shape":
            cb = QComboBox()
            for k, n in (("rect", "Retângulo"), ("rounded", "Arredondado"), ("ellipse", "Elipse"),
                         ("triangle", "Triângulo"), ("star", "Estrela"), ("line", "Linha"), ("arrow", "Seta")):
                cb.addItem(n, k)
            cb.setCurrentIndex(max(0, cb.findData(o["shape"])))
            cb.currentIndexChanged.connect(lambda _: o.__setitem__("shape", cb.currentData()))
            self.opt_lay.addWidget(cb)
            f = QCheckBox("Preenchimento")
            f.setChecked(o["shape_fill"])
            f.toggled.connect(lambda v: o.__setitem__("shape_fill", v))
            self.opt_lay.addWidget(f)
            self._opt_spin("Contorno", "shape_stroke", 0, 200, " px")
            self._opt_spin("Espessura da linha", "size", 1, 400, "")
            h = QLabel("  Shift: proporcional")
            h.setObjectName("Muted")
            self.opt_lay.addWidget(h)
        elif t == "gradient":
            cb = QComboBox()
            cb.addItem("Linear", "linear")
            cb.addItem("Radial", "radial")
            cb.setCurrentIndex(max(0, cb.findData(o["gradient"])))
            cb.currentIndexChanged.connect(lambda _: o.__setitem__("gradient", cb.currentData()))
            self.opt_lay.addWidget(cb)
            tr = QCheckBox("Até transparente")
            tr.setChecked(o.get("gradient_transparent", False))
            tr.toggled.connect(lambda v: o.__setitem__("gradient_transparent", v))
            self.opt_lay.addWidget(tr)
            self._opt_spin("Opacidade", "opacity", 1, 100, "%")
        elif t == "crop":
            h = QLabel("Arraste para escolher a área")
            h.setObjectName("Muted")
            self.opt_lay.addWidget(h)
            self.crop_ok = QPushButton("Recortar")
            self.crop_ok.setObjectName("Primary")
            self.crop_ok.setEnabled(self.canvas.crop_rect is not None)
            self.crop_ok.clicked.connect(self.canvas.apply_crop)
            self.opt_lay.addWidget(self.crop_ok)
        elif t == "move":
            h = QLabel("Arraste para mover o conteúdo da camada atual")
            h.setObjectName("Muted")
            self.opt_lay.addWidget(h)
        elif t == "text":
            h = QLabel("Clique na imagem onde o texto deve começar")
            h.setObjectName("Muted")
            self.opt_lay.addWidget(h)
        self.opt_lay.addStretch(1)
        for ic, tip, fn in (("undo", "Desfazer (Ctrl+Z)", self.undo), ("redo", "Refazer (Ctrl+Shift+Z)", self.redo),
                            ("minus", "Diminuir zoom", lambda: self.canvas.zoom_by(1 / 1.25)),
                            ("plus", "Aumentar zoom", lambda: self.canvas.zoom_by(1.25)),
                            ("fit", "Ajustar à janela", self.canvas.fit)):
            b = tool_button(ic, tip, size=18)
            b.clicked.connect(fn)
            self.opt_lay.addWidget(b)

    def _crop_pending(self, on):
        if hasattr(self, "crop_ok"):
            try:
                self.crop_ok.setEnabled(on)
            except RuntimeError:
                pass

    def _text_at(self, x, y):
        dlg = TextDialog(self.canvas.fg, self)
        if dlg.exec_() == QDialog.Accepted and dlg.text.toPlainText().strip():
            self.canvas.place_text(x, y, dlg.text.toPlainText(), dlg.qfont(), dlg.color.color)

    def on_layer_selected(self):
        self.cancel_adjust(silent=True)

    # ------------------------------------------------------------ ajustes
    def _adjust_changed(self, params):
        if not self.doc:
            return
        self._adj_params = params
        self._adj_timer.start(120)

    def _run_adjust_preview(self):
        if self._adj_worker is not None:
            self._adj_pending = True
            return
        idx = self.doc.active
        src = self.doc.current.float()
        params = self._adj_params
        mask = self.canvas.selection
        # pré-visualização em resolução reduzida quando a imagem é grande
        h, w = src.shape[:2]
        big = max(h, w) > 1800

        def work():
            if big:
                from ..core.imaging import resize
                k = 1800.0 / max(h, w)
                sm = resize(src, w * k, h * k, "bilinear")
                out = A.apply(sm, params, with_geometry=False)
                out = resize(out, w, h, "bilinear")
            else:
                out = A.apply(src, params, with_geometry=False)
            if mask is not None:
                m = mask[..., None]
                out = out * m + src * (1 - m)
            return (np.clip(out * 255 + 0.5, 0, 255)).astype(np.uint8)

        def done(px):
            self._adj_worker = None
            if self._adj_params is not None and self.doc is not None and self.doc.active == idx:
                self.canvas.preview = (idx, px)
                self.canvas.update()
            if self._adj_pending:
                self._adj_pending = False
                self._run_adjust_preview()
        self._adj_worker = run_async(self, work, done)

    def _adjust_auto(self):
        if self.doc:
            p = A.normalize(smart.auto_enhance(self.doc.current.float()))
            self.adjust.set_params(p, emit=True)

    def commit_adjust(self):
        if not self.doc or self._adj_params is None or A.is_default(self._adj_params):
            return
        params = self._adj_params
        L = self.doc.current
        src = L.float()
        mask = self.canvas.selection

        def work():
            out = A.apply(src, params, with_geometry=False)
            if mask is not None:
                m = mask[..., None]
                out = out * m + src * (1 - m)
            return out

        def done(out):
            L2 = self.doc.begin_pixel_edit("Ajustes")
            L2.set_float(out)
            self.canvas.preview = None
            self._adj_params = None
            self.adjust.set_params(A.default_params())
            self.doc.changed()
            self.main.toast("Ajustes aplicados")
        run_async(self, work, done, status="Aplicando ajustes…")

    def cancel_adjust(self, silent=False):
        self._adj_params = None
        self.canvas.preview = None
        self.adjust.set_params(A.default_params())
        self.canvas.update()

    # ------------------------------------------------------------ efeitos e IA
    def _apply_to_layer(self, fn, label, status, respect_selection=True):
        if not self.doc:
            return
        src = self.doc.current.float()
        mask = self.canvas.selection if respect_selection else None

        def work():
            out = fn(src)
            if mask is not None and out.shape == src.shape:
                m = mask[..., None]
                out = out * m + src * (1 - m)
            return out

        def done(out):
            L = self.doc.begin_pixel_edit(label)
            L.set_float(out)
            self.doc.changed()
        run_async(self, work, done, status=status)

    def apply_effect(self, eid, params=None):
        e = effects.EFFECTS_BY_ID[eid]
        self._apply_to_layer(lambda a: effects.run(eid, a, params), e[1], "Aplicando “%s”…" % e[1])

    def open_effect(self, eid):
        if not self.doc:
            return
        self.cancel_adjust(silent=True)
        dlg = EffectDialog(self, eid)
        dlg.show()

    # ------------------------------------------------------------ máscaras
    def mask_add(self):
        if self.doc:
            self.doc.add_mask(self.canvas.selection)
            self.set_mask_edit(True)

    def mask_to_selection(self):
        if self.doc and self.doc.current.mask is not None:
            self.canvas.set_selection(self.doc.current.mask.astype(np.float32) / 255.0)

    def set_mask_edit(self, on):
        if on and self.doc and self.doc.current.mask is None:
            self.doc.add_mask(None)
        self.canvas.edit_mask = bool(on)
        if on:
            if self.canvas.tool not in ("brush", "eraser"):
                self.set_tool("brush")
            self.main.toast("Editando a máscara: pincel esconde, borracha revela")
        self.layers.mask_edit.blockSignals(True)
        self.layers.mask_edit.setChecked(bool(on))
        self.layers.mask_edit.blockSignals(False)
        self.canvas.update()

    def _heal(self, mask):
        """Remoção de objetos pintados com a ferramenta Reparar (em segundo plano)."""
        src = self.doc.current.float()
        self.canvas.update()

        def done(out):
            L = self.doc.begin_pixel_edit("Reparar")
            L.set_float(out)
            self.doc.changed()
        run_async(self, lambda: smart.repair(src, mask), done, status="Removendo com " + ai_inpaint.method_label() + "…")

    def smart_enhance(self):
        def fn(src):
            return A.apply(src, smart.auto_enhance(src), with_geometry=False)
        self._apply_to_layer(fn, "Aprimorar automaticamente", "Analisando e aprimorando…")

    def smart_remove_bg(self, ask=True):
        if not self.doc:
            return
        o = {"quality": "auto", "detail": 0.75, "shift": 0.0, "feather": 0.0, "decon": True, "output": "mask"}
        if ask:
            dlg = RemoveBgDialog(self)
            if dlg.exec_() != QDialog.Accepted:
                return
            o = dlg.options()
        src = self.doc.current.float()

        def work():
            return ai_segment.remove_background(src, o["quality"], o["detail"], o["decon"], o["shift"], o["feather"])

        def done(res):
            img, m = res
            d = self.doc
            if o["output"] == "layer":
                d.duplicate_layer()
                L = d.begin_pixel_edit("Recortar objeto")
                img2 = img.copy()
                img2[..., 3] *= m
                L.set_float(img2)
                L.name = "Objeto recortado"
                d.layers[d.active - 1].visible = False
            elif o["output"] == "apply":
                L = d.begin_pixel_edit("Remover fundo")
                img2 = img.copy()
                img2[..., 3] *= m
                L.set_float(img2)
            else:
                L = d.begin_pixel_edit("Remover fundo")
                L.set_float(img)
                L.mask = np.clip(m * 255 + 0.5, 0, 255).astype(np.uint8)
            d.changed()
            self.side_tabs.setCurrentIndex(0)
            self.main.toast("Fundo removido" + (" — refine com “Editar máscara”" if o["output"] == "mask" else ""))
        run_async(self, work, done, status="Removendo o fundo (%s)…" % ai_segment.model_in_use(o["quality"]))

    def smart_remove_text(self):
        if self.doc:
            dlg = TextRemoveDialog(self)
            dlg.show()

    def smart_vectorize(self):
        if not self.doc:
            return
        name = os.path.splitext(os.path.basename(self.doc.path or "imagem"))[0]

        def to_layer(arr):
            self.doc.add_layer(np.clip(arr * 255 + 0.5, 0, 255).astype(np.uint8), "Vetorizada")
        VectorizeDialog(self, lambda: self.doc.flatten(), to_layer, name).exec_()

    def smart_blur_background(self):
        if not self.doc:
            return
        from ..core import effects as fx

        def fn(src):
            m = smart.subject_mask(src)[..., None]
            r = max(4, int(max(src.shape[:2]) / 90))
            bl = fx.blur_lens(src, r, 45)
            return src * m + bl * (1 - m)
        self._apply_to_layer(fn, "Desfocar o fundo", "Desfocando o fundo…", False)

    def smart_select_subject(self):
        if not self.doc:
            return
        src = self.doc.current.float()
        run_async(self, smart.subject_mask, lambda m: self.canvas.set_selection(m), src, status="Detectando o objeto…")

    def smart_superres(self, factor):
        if not self.doc:
            return
        from ..core.hw import profile
        if self.doc.width * factor * self.doc.height * factor > profile().max_pixels:
            QMessageBox.information(self, "Super resolução", "A imagem ficaria grande demais.")
            return
        layers = [L.float() for L in self.doc.layers]

        def work():
            return [smart.super_resolution(a, factor) for a in layers]

        def done(outs):
            d = self.doc
            d.checkpoint("Super resolução")
            from ..core.document import Layer
            new = []
            for L, a in zip(d.layers, outs):
                n = Layer.from_snapshot(L.snapshot())
                n.set_float(a)
                new.append(n)
            d.layers = new
            d.height, d.width = new[0].pixels.shape[:2]
            self.canvas.set_selection(None)
            d.changed()
            self.canvas.fit()
            self.main.toast("Imagem ampliada para %d × %d" % (d.width, d.height))
        run_async(self, work, done, status="Ampliando com super resolução…")

    def smart_denoise(self):
        self._apply_to_layer(lambda a: smart.denoise(a, 60), "Reduzir ruído", "Reduzindo ruído…")

    def smart_straighten(self):
        if not self.doc:
            return
        ang = smart.auto_straighten_angle(self.doc.current.float())
        if abs(ang) < 0.2:
            self.main.toast("A imagem já parece reta")
            return
        self._apply_to_layer(lambda a: _rotate_keep(a, ang), "Endireitar", "Endireitando %.1f°…" % ang, False)

    def smart_repair_selection(self):
        if not self.doc or self.canvas.selection is None:
            QMessageBox.information(self, "Remover objetos", "Selecione o objeto a remover (laço, varinha ou "
                                    "“Selecionar objeto”), ou pinte sobre ele com a ferramenta Reparar (J).")
            self.set_tool("heal")
            return
        mask = self.canvas.selection
        self._apply_to_layer(lambda a: smart.repair(a, mask), "Remover objetos",
                             "Removendo com " + ai_inpaint.method_label() + "…", False)
        self.canvas.set_selection(None)

    def smart_palette(self):
        if self.doc:
            run_async(self, lambda: smart.palette(self.doc.flatten(), 6), self.smart.show_palette,
                      status="Analisando as cores…")

    # ------------------------------------------------------------ arquivo
    def action_new(self):
        dlg = NewDocDialog(self)
        if dlg.exec_() == QDialog.Accepted:
            self.new_doc(Document(dlg.w.value(), dlg.h.value(), dlg.background()), "Sem título")

    def open_path(self, path):
        try:
            low = path.lower()
            if low.endswith(".plab"):
                d = Document.load_project(path)
            elif low.endswith((".psd", ".ora")):
                from ..core import formats
                W, H, layers = formats.load_layers(path)
                d = Document.from_layers(W, H, layers)
                d.path = None
            else:
                img = load_image(path)
                d = Document.from_image(img, os.path.basename(path))
                d.exif = img.info.get("exif")
                d.path = None
            self.new_doc(d, os.path.basename(path))
            self.main.add_recent(path)
            return True
        except Exception as e:
            QMessageBox.warning(self, "Abrir", "Não foi possível abrir o arquivo:\n%s" % e)
            return False

    def open_array(self, arr, name="Imagem"):
        d = Document(arr.shape[1], arr.shape[0])
        from ..core.document import Layer
        d.layers = [Layer(np.clip(arr * 255 + 0.5, 0, 255).astype(np.uint8), name)]
        self.new_doc(d, name)

    def action_open(self):
        from ..core import formats
        paths, _ = QFileDialog.getOpenFileNames(self, "Abrir", self.main.last_dir(), formats.open_filter())
        for p in paths:
            self.main.set_last_dir(p)
            self.open_path(p)

    def action_open_layer(self):
        if not self.doc:
            return
        from ..core import formats
        path, _ = QFileDialog.getOpenFileName(self, "Abrir como camada", self.main.last_dir(), formats.open_filter(False))
        if path:
            img = load_image(path)
            if img.width > self.doc.width or img.height > self.doc.height:
                img.thumbnail((self.doc.width, self.doc.height), Image.LANCZOS)
            self.doc.add_layer(np.asarray(img, np.uint8), os.path.basename(path))

    def action_save(self, save_as=False):
        if not self.doc:
            return False
        path = self.doc.path
        if save_as or not path:
            path, _ = QFileDialog.getSaveFileName(self, "Salvar projeto", os.path.join(self.main.last_dir(), "projeto.plab"),
                                                  "Projeto PixelLab (*.plab)")
            if not path:
                return False
            if not path.lower().endswith(".plab"):
                path += ".plab"
        self.doc.save_project(path)
        i = self.docs.index(self.doc)
        self.tabs.setTabText(i, os.path.basename(path))
        self.main.add_recent(path)
        self.main.toast("Projeto salvo")
        return True

    def action_export(self):
        if not self.doc:
            return
        dlg = ExportDialog(self)
        if dlg.exec_() != QDialog.Accepted:
            return
        ext = dlg.ext()
        base = os.path.splitext(os.path.basename(self.doc.path or "imagem"))[0]
        path, _ = QFileDialog.getSaveFileName(self, "Exportar", os.path.join(self.main.last_dir(), base + "." + ext),
                                              "%s (*.%s)" % (dlg.fmt.currentText(), ext))
        if not path:
            return
        if "." not in os.path.basename(path):
            path += "." + ext
        self.main.set_last_dir(path)
        k = int(dlg.scale.currentText()[:-1]) / 100.0
        doc, q, bits = self.doc, dlg.q.value(), 16 if dlg.bits16.isChecked() else 8
        exif = getattr(doc, "exif", None) if dlg.meta.isChecked() else None
        layered = path.lower().endswith((".psd", ".ora"))
        layers = doc.export_layers() if layered else None
        arr = None if layered else doc.flatten()

        def work():
            from ..core import imaging
            ls, a = layers, arr
            if k != 1:
                nw, nh = max(1, int(doc.width * k)), max(1, int(doc.height * k))
                if ls:
                    ls = [(n, np.asarray(Image.fromarray(px, "RGBA").resize((nw, nh), Image.LANCZOS)), v, o, b) for n, px, v, o, b in ls]
                else:
                    a = imaging.resize(a, nw, nh)
            save_image(a, path, q, bits, exif, ls)
            return path

        run_async(self, work, lambda p: self.main.toast("Exportado: " + os.path.basename(p)), status="Exportando…")

    def action_send_board(self):
        if self.doc:
            self.sendToBoard.emit(self.doc.flatten())

    # ------------------------------------------------------------ edição
    def undo(self):
        if self.doc:
            self.doc.undo()

    def redo(self):
        if self.doc:
            self.doc.redo()

    def select_all(self):
        if self.doc:
            self.canvas.set_selection(np.ones((self.doc.height, self.doc.width), np.float32))

    def deselect(self):
        self.canvas.set_selection(None)

    def invert_selection(self):
        if self.doc:
            s = self.canvas.selection
            self.canvas.set_selection(np.ones((self.doc.height, self.doc.width), np.float32) if s is None else 1 - s)

    def delete_selection(self):
        if self.doc and self.canvas.selection is not None:
            L = self.doc.begin_pixel_edit("Apagar")
            L.pixels[..., 3] = (L.pixels[..., 3] * (1 - self.canvas.selection)).astype(np.uint8)
            self.doc.changed()

    def fill_selection(self):
        if self.doc:
            m = self.canvas.selection if self.canvas.selection is not None else np.ones((self.doc.height, self.doc.width), np.float32)
            self.canvas.fill_mask(m, self.canvas.fg)

    def copy(self):
        if not self.doc:
            return
        arr = self.doc.current.float()
        bb = self.canvas.selection_bbox()
        if bb:
            arr = arr.copy()
            arr[..., 3] *= self.canvas.selection
            x0, y0, x1, y1 = bb
            arr = arr[y0:y1, x0:x1]
        QApplication.clipboard().setImage(np_qimage(np.clip(arr * 255, 0, 255).astype(np.uint8)))
        self.main.toast("Copiado")

    def paste(self):
        img = QApplication.clipboard().image()
        if img.isNull():
            return
        arr = qimage_to_np(img)
        if not self.doc:
            self.open_array(arr, "Colado")
            return
        self.doc.add_layer(np.clip(arr * 255 + 0.5, 0, 255).astype(np.uint8), "Colado")

    def crop_to_selection(self):
        bb = self.canvas.selection_bbox()
        if bb:
            self.doc.crop(*bb)
            self.canvas.set_selection(None)
            self.canvas.fit()

    def resize_image(self):
        if not self.doc:
            return
        dlg = SizeDialog("Redimensionar imagem", self.doc.width, self.doc.height, self)
        if dlg.exec_() == QDialog.Accepted:
            self.doc.resize(dlg.w.value(), dlg.h.value())
            self.canvas.set_selection(None)
            self.canvas.fit()

    def resize_canvas(self):
        if not self.doc:
            return
        dlg = SizeDialog("Tamanho da tela", self.doc.width, self.doc.height, self, anchor=True)
        if dlg.exec_() == QDialog.Accepted:
            self.doc.resize_canvas(dlg.w.value(), dlg.h.value())
            self.canvas.set_selection(None)
            self.canvas.fit()

    def flatten_image(self):
        if self.doc and len(self.doc.layers) > 1:
            flat = self.doc.flatten()
            self.doc.checkpoint("Achatar imagem")
            from ..core.document import Layer
            L = Layer(np.zeros((1, 1, 4), np.uint8), "Imagem")
            L.set_float(flat)
            self.doc.layers = [L]
            self.doc.active = 0
            self.doc.changed()

    def toggle_lock(self):
        if self.doc:
            self.doc.set_layer_prop(self.doc.active, locked=not self.doc.current.locked)

    # ------------------------------------------------------------ assistente
    def execute_actions(self, acts, report=None):
        """Executa ações do assistente em sequência (cada etapa espera a anterior)."""
        from ..cli import apply_action
        from ..core import presets as P
        queue = list(acts)

        def step():
            if not queue:
                if report:
                    report()
                return
            a = queue.pop(0)
            k = a.get("action")
            if k in ("generate", "note"):
                self.main.dispatch_global(a)
                return step()
            if not self.doc:
                self.main.toast("Abra uma imagem no Editor primeiro")
                return
            name = a.get("name")
            if k == "tool" and name in ("undo", "redo"):
                (self.doc.undo if name == "undo" else self.doc.redo)()
                return step()
            if k == "tool" and name == "rotate":
                deg = a.get("degrees", 90)
                if deg == 180:
                    self.doc.rotate90(True)
                    self.doc.rotate90(True)
                else:
                    self.doc.rotate90(deg > 0)
                self.canvas.fit()
                return step()
            if k == "tool" and name == "flip":
                self.doc.flip(a.get("direction", "h") == "h")
                return step()
            if k == "tool" and name == "export":
                self.action_export()
                return step()
            if k == "tool" and name == "vectorize":
                self.smart_vectorize()
                return step()
            if k == "tool" and name == "remove_text":
                src = self.doc.current.float()

                def done_tx(res):
                    L = self.doc.begin_pixel_edit("Remover textos e logomarcas")
                    L.set_float(res[0])
                    self.doc.changed()
                    step()
                from ..core.ai import textremove as trm
                run_async(self, lambda: trm.remove(src), done_tx, status="Removendo textos e logomarcas…")
                return
            if k == "tool" and name == "select_subject":
                src = self.doc.current.float()
                run_async(self, smart.subject_mask, lambda m: (self.canvas.set_selection(m), step()), src,
                          status="Selecionando o objeto…")
                return
            if k == "tool" and name == "repair_selection":
                if self.canvas.selection is None:
                    self.main.toast("Selecione primeiro o que deve ser removido")
                    return step()
                mask = self.canvas.selection
                fn = lambda x: smart.repair(x, mask)
                label = "Remover objetos"
            elif k == "tool" and name == "upscale":
                layers = [L.float() for L in self.doc.layers]
                f = a.get("factor", 2)

                def done_up(outs):
                    from ..core.document import Layer
                    d = self.doc
                    d.checkpoint("Super resolução")
                    new = []
                    for L, arr in zip(d.layers, outs):
                        n = Layer.from_snapshot(L.snapshot())
                        n.set_float(arr)
                        n.mask = None if L.mask is None else np.asarray(
                            Image.fromarray(L.mask).resize((arr.shape[1], arr.shape[0]), Image.LANCZOS), np.uint8)
                        new.append(n)
                    d.layers = new
                    d.height, d.width = new[0].pixels.shape[:2]
                    self.canvas.set_selection(None)
                    d.changed()
                    self.canvas.fit()
                    step()
                run_async(self, lambda: [smart.super_resolution(x, f) for x in layers], done_up, status="Ampliando %d×…" % f)
                return
            elif k == "tool" and name == "remove_bg":
                src = self.doc.current.float()

                def done_bg(res):
                    img, m = res
                    L = self.doc.begin_pixel_edit("Remover fundo")
                    L.set_float(img)
                    L.mask = np.clip(m * 255 + 0.5, 0, 255).astype(np.uint8)
                    self.doc.changed()
                    step()
                from ..core.ai import segment as seg
                run_async(self, lambda: seg.remove_background(src), done_bg, status="Removendo o fundo…")
                return
            else:
                fn = lambda x, a=a: apply_action(x, a)
                label = {"adjust": "Ajustes (assistente)", "effect": "Efeito (assistente)",
                         "look": "Look “%s”" % a.get("name", "")}.get(k, "Assistente")
            src = self.doc.current.float()
            mask = self.canvas.selection if k in ("adjust", "effect", "look") else None

            def done(out, label=label):
                if mask is not None:
                    m = mask[..., None]
                    out = out * m + src * (1 - m)
                L = self.doc.begin_pixel_edit(label)
                L.set_float(out)
                self.doc.changed()
                step()
            run_async(self, lambda: fn(src), done, status=label + "…")
        step()

    # ------------------------------------------------------------ menus
    def build_menus(self, menubar):
        m = self.main
        f = menubar.addMenu("&Arquivo")
        m.act(f, "Novo…", self.action_new, "Ctrl+N", "plus")
        m.act(f, "Abrir…", self.action_open, "Ctrl+O", "open")
        m.act(f, "Abrir como camada…", self.action_open_layer, "Ctrl+Shift+O")
        m.recent_menu(f)
        f.addSeparator()
        m.act(f, "Salvar projeto", self.action_save, "Ctrl+S", "save")
        m.act(f, "Salvar projeto como…", lambda: self.action_save(True), "Ctrl+Shift+S")
        m.act(f, "Exportar imagem…", self.action_export, "Ctrl+E", "export")
        m.act(f, "Exportar como SVG (vetorizado)…", self.smart_vectorize, None, "pen")
        f.addSeparator()
        m.act(f, "Enviar para o Quadro", self.action_send_board, None, "board")
        m.act(f, "Enviar para Fotos (ajustes)", lambda: m.photos.open_array(self.doc.flatten()) if self.doc else None, None, "photos")
        f.addSeparator()
        m.act(f, "Sair", m.close, "Ctrl+Q")

        e = menubar.addMenu("&Editar")
        m.act(e, "Desfazer", self.undo, "Ctrl+Z", "undo")
        m.act(e, "Refazer", self.redo, "Ctrl+Shift+Z", "redo")
        e.addSeparator()
        m.act(e, "Copiar", self.copy, "Ctrl+C", "copy")
        m.act(e, "Colar como camada", self.paste, "Ctrl+V")
        e.addSeparator()
        m.act(e, "Selecionar tudo", self.select_all, "Ctrl+A")
        m.act(e, "Desmarcar", self.deselect, "Ctrl+D")
        m.act(e, "Inverter seleção", self.invert_selection, "Ctrl+I")
        m.act(e, "Selecionar objeto (IA)", self.smart_select_subject, "Ctrl+Shift+A", "subject")
        e.addSeparator()
        m.act(e, "Preencher com a cor principal", self.fill_selection, "Shift+F5", "fill")
        m.act(e, "Apagar seleção", self.delete_selection, "Delete")

        im = menubar.addMenu("&Imagem")
        m.act(im, "Redimensionar imagem…", self.resize_image, "Ctrl+Alt+I")
        m.act(im, "Tamanho da tela…", self.resize_canvas, "Ctrl+Alt+C")
        m.act(im, "Recortar para a seleção", self.crop_to_selection)
        im.addSeparator()
        m.act(im, "Girar 90° à direita", lambda: self.doc and (self.doc.rotate90(True), self.canvas.fit()), None, "rotate")
        m.act(im, "Girar 90° à esquerda", lambda: self.doc and (self.doc.rotate90(False), self.canvas.fit()))
        m.act(im, "Espelhar horizontalmente", lambda: self.doc and self.doc.flip(True), None, "flip")
        m.act(im, "Espelhar verticalmente", lambda: self.doc and self.doc.flip(False))
        im.addSeparator()
        m.act(im, "Super resolução 2×", lambda: self.smart_superres(2), None, "zoom")
        m.act(im, "Super resolução 4×", lambda: self.smart_superres(4), None, "zoom")
        m.act(im, "Remover textos e logomarcas…", self.smart_remove_text, "Ctrl+Shift+T", "text")
        m.act(im, "Vetorizar (SVG)…", self.smart_vectorize, "Ctrl+Shift+V", "pen")
        m.act(im, "Achatar imagem", self.flatten_image)

        la = menubar.addMenu("&Camada")
        m.act(la, "Nova camada", lambda: self.doc and self.doc.add_layer(), "Ctrl+Shift+N", "plus")
        m.act(la, "Duplicar camada", lambda: self.doc and self.doc.duplicate_layer(), "Ctrl+J", "copy")
        m.act(la, "Excluir camada", lambda: self.doc and self.doc.delete_layer(), None, "trash")
        m.act(la, "Mesclar com a de baixo", lambda: self.doc and self.doc.merge_down(), "Ctrl+M", "merge")
        m.act(la, "Bloquear/desbloquear", self.toggle_lock)
        la.addSeparator()
        m.act(la, "Remover fundo (IA)", self.smart_remove_bg, None, "subject")
        m.act(la, "Aprimorar automaticamente (IA)", self.smart_enhance, "Ctrl+Shift+E", "magic")

        fx = menubar.addMenu("E&feitos")
        cats = {}
        for eid, name, cat, fn, _params in effects.EFFECTS:
            if cat not in cats:
                cats[cat] = fx.addMenu(cat)
            m.act(cats[cat], name + ("…" if _params else ""), lambda _=False, i=eid: self.open_effect(i))

        v = menubar.addMenu("E&xibir")
        m.act(v, "Aumentar zoom", lambda: self.canvas.zoom_by(1.25), "Ctrl++", "plus")
        m.act(v, "Diminuir zoom", lambda: self.canvas.zoom_by(1 / 1.25), "Ctrl+-", "minus")
        m.act(v, "Ajustar à janela", self.canvas.fit, "Ctrl+0", "fit")
        m.act(v, "Tamanho real (100%)", self.canvas.actual, "Ctrl+1")
        m.view_menu_common(v)

        tl = menubar.addMenu("&Ferramentas")
        for tid, ic, tip, key in TOOLS:
            m.act(tl, tip.split(" (")[0], lambda _=False, t=tid: self.set_tool(t), key or None, ic)
        m.act(tl, "Trocar cores", self.swap_colors, "X")


def _rotate_keep(arr, ang):
    """Gira e amplia levemente para preencher, mantendo o tamanho original."""
    from ..core.adjustments import geometry
    from ..core.imaging import resize
    h, w = arr.shape[:2]
    out = geometry(arr, {"rotate": ang})
    return resize(out, w, h, "lanczos")
