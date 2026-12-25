"""Modo Fotos: biblioteca, revelação não destrutiva, looks, recorte e edição em lote."""
import copy
import os

import numpy as np
from PIL import Image
from PyQt5.QtCore import Qt, QTimer, QSize, pyqtSignal
from PyQt5.QtGui import QIcon, QPixmap, QColor
from PyQt5.QtWidgets import (QWidget, QHBoxLayout, QVBoxLayout, QPushButton, QListWidget,
                             QListWidgetItem, QLabel, QFileDialog, QComboBox, QFrame, QSlider,
                             QDialog, QFormLayout, QSpinBox, QDialogButtonBox, QProgressBar,
                             QRadioButton, QMessageBox, QAbstractItemView, QListView, QSplitter,
                             QToolButton)

from ..core import adjustments as A
from ..core import library, smart
from ..core.imaging import load_image, pil_to_np, fit_preview, np_to_pil, save_image
from . import theme
from .common import AdjustmentPanel, ImageView, run_async, Worker, tool_button, np_to_pixmap, section_label
from .widgets import Splitter, FlowBar


def _thumbs(paths, size=160):
    out = []
    for p in paths:
        try:
            im = Image.open(p)
            im.draft("RGB", (size * 2, size * 2))
            from PIL import ImageOps
            im = ImageOps.exif_transpose(im).convert("RGBA")
            im.thumbnail((size, size))
            out.append((p, np.asarray(im, np.float32) / 255.0))
        except Exception:
            out.append((p, None))
    return out


class BatchDialog(QDialog):
    def __init__(self, n, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Exportar / editar em lote")
        f = QFormLayout(self)
        f.addRow(QLabel("<b>%d foto(s) selecionada(s)</b>" % n))
        self.own = QRadioButton("Usar a edição de cada foto")
        self.cur = QRadioButton("Aplicar os ajustes atuais a todas")
        self.own.setChecked(True)
        f.addRow(self.own)
        f.addRow(self.cur)
        self.fmt = QComboBox()
        self.fmt.addItems(["JPEG", "PNG", "WebP", "TIFF"])
        self.q = QSpinBox()
        self.q.setRange(10, 100)
        self.q.setValue(90)
        self.size = QComboBox()
        self.size.addItems(["Tamanho original", "4096 px", "2048 px", "1600 px", "1080 px"])
        f.addRow("Formato", self.fmt)
        f.addRow("Qualidade", self.q)
        f.addRow("Lado maior", self.size)
        self.dest = QPushButton("Escolher pasta de destino…")
        self.dest.clicked.connect(self._dest)
        self.folder = None
        f.addRow("Destino", self.dest)
        self.bar = QProgressBar()
        self.bar.setVisible(False)
        f.addRow(self.bar)
        self.bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.bb.button(QDialogButtonBox.Ok).setText("Exportar")
        self.bb.button(QDialogButtonBox.Cancel).setText("Fechar")
        self.bb.button(QDialogButtonBox.Ok).setEnabled(False)
        f.addRow(self.bb)

    def _dest(self):
        d = QFileDialog.getExistingDirectory(self, "Pasta de destino")
        if d:
            self.folder = d
            self.dest.setText(os.path.basename(d) or d)
            self.bb.button(QDialogButtonBox.Ok).setEnabled(True)

    def ext(self):
        return {"JPEG": "jpg", "PNG": "png", "WebP": "webp", "TIFF": "tif"}[self.fmt.currentText()]

    def max_side(self):
        t = self.size.currentText()
        return 0 if t.startswith("Tamanho") else int(t.split()[0])


class PhotosMode(QWidget):
    title = "Fotos"
    openInEditor = pyqtSignal(object, str)

    def __init__(self, main):
        super().__init__()
        self.main = main
        self.folder = None
        self.path = None
        self.full = None
        self.base = None
        self.params = A.default_params()
        self._worker = None
        self._pending = False
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.split = Splitter("photos")
        lay.addWidget(self.split)

        # ---- biblioteca
        lib = QFrame()
        lib.setObjectName("SideL")
        lib.setMinimumWidth(150)
        ll = QVBoxLayout(lib)
        ll.setContentsMargins(8, 8, 8, 8)
        ll.addWidget(section_label("Biblioteca"))
        b = QPushButton("  Escolher pasta de fotos…")
        b.setIcon(theme.icon("open", 18))
        b.clicked.connect(self.choose_folder)
        ll.addWidget(b)
        b2 = QPushButton("  Abrir foto avulsa…")
        b2.setIcon(theme.icon("image", 18))
        b2.clicked.connect(self.open_file_dialog)
        ll.addWidget(b2)
        self.folder_lab = QLabel("Nenhuma pasta")
        self.folder_lab.setObjectName("Muted")
        self.folder_lab.setWordWrap(True)
        ll.addWidget(self.folder_lab)
        self.filter = QComboBox()
        self.filter.addItems(["Todas as fotos", "Somente editadas", "Não editadas"])
        self.filter.currentIndexChanged.connect(self._apply_filter)
        ll.addWidget(self.filter)
        self.grid = QListWidget()
        self.grid.setViewMode(QListView.IconMode)
        self.grid.setIconSize(QSize(92, 92))
        self.grid.setGridSize(QSize(104, 116))
        self.grid.setUniformItemSizes(True)
        self.grid.setResizeMode(QListView.Adjust)
        self.grid.setMovement(QListView.Static)
        self.grid.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.grid.setWordWrap(True)
        self.grid.currentItemChanged.connect(self._grid_current)
        ll.addWidget(self.grid, 1)
        hint = QLabel("Ctrl/Shift + clique seleciona várias fotos para o lote.")
        hint.setWordWrap(True)
        hint.setObjectName("Muted")
        ll.addWidget(hint)
        sync = QPushButton("Sincronizar ajustes com as selecionadas")
        sync.setToolTip("Copia os ajustes da foto aberta para todas as fotos selecionadas")
        sync.clicked.connect(self.sync_selected)
        ll.addWidget(sync)
        batch = QPushButton("  Exportar em lote…")
        batch.setIcon(theme.icon("batch", 18))
        batch.clicked.connect(self.batch_export)
        ll.addWidget(batch)
        self.split.addWidget(lib)

        # ---- centro
        center = QWidget()
        cv = QVBoxLayout(center)
        cv.setContentsMargins(0, 0, 0, 0)
        cv.setSpacing(0)
        top = FlowBar()
        tl = top.flow
        self.name_lab = QLabel("")
        self.name_lab.setObjectName("H2")
        tl.addWidget(self.name_lab)
        tl.addStretch(1)
        self.prev_btn = tool_button("up", "Foto anterior (←)")
        self.prev_btn.setIcon(theme.icon("undo", 20))
        self.prev_btn.clicked.connect(lambda: self.step(-1))
        self.next_btn = tool_button("redo", "Próxima foto (→)")
        self.next_btn.clicked.connect(lambda: self.step(1))
        tl.addWidget(self.prev_btn)
        tl.addWidget(self.next_btn)
        tl.addSpacing(12)
        self.cmp_btn = tool_button("compare", "Comparar antes/depois", True, text="Comparar")
        self.cmp_btn.toggled.connect(self._compare)
        tl.addWidget(self.cmp_btn)
        self.crop_btn = tool_button("crop", "Recortar e endireitar", True, text="Recortar")
        self.crop_btn.toggled.connect(self._crop_mode)
        tl.addWidget(self.crop_btn)
        for ic, tip, fn in (("rotate", "Girar 90°", self.rotate90), ("flip", "Espelhar", self.flip),
                            ("fit", "Ajustar à janela", lambda: self.view.fit())):
            bt = tool_button(ic, tip)
            bt.clicked.connect(fn)
            tl.addWidget(bt)
        cv.addWidget(top)

        self.crop_bar = FlowBar()
        cb = self.crop_bar.flow
        cb.addWidget(QLabel("Proporção"))
        self.aspect = QComboBox()
        for n, v in (("Livre", None), ("Original", "orig"), ("Quadrado 1:1", 1.0), ("4:3", 4 / 3.0), ("3:2", 1.5),
                     ("16:9", 16 / 9.0), ("4:5 (retrato)", 0.8), ("9:16 (story)", 9 / 16.0)):
            self.aspect.addItem(n, v)
        self.aspect.currentIndexChanged.connect(self._aspect)
        cb.addWidget(self.aspect)
        cb.addSpacing(16)
        cb.addWidget(QLabel("Endireitar"))
        self.straight = QSlider(Qt.Horizontal)
        self.straight.setRange(-450, 450)
        self.straight.setMinimumWidth(160)
        self.straight.valueChanged.connect(self._straight)
        self.straight_lab = QLabel("0,0°")
        cb.addWidget(self.straight)
        cb.addWidget(self.straight_lab)
        auto = QPushButton("Auto")
        auto.setToolTip("Detectar horizonte automaticamente")
        auto.clicked.connect(self.auto_straighten)
        cb.addWidget(auto)
        rs = QPushButton("Redefinir")
        rs.clicked.connect(self.reset_crop)
        cb.addWidget(rs)
        cb.addStretch(1)
        done = QPushButton("Concluir")
        done.setObjectName("Primary")
        done.clicked.connect(lambda: self.crop_btn.setChecked(False))
        cb.addWidget(done)
        self.crop_bar.setVisible(False)
        cv.addWidget(self.crop_bar)

        self.view = ImageView()
        self.view.placeholder = "Escolha uma pasta de fotos à esquerda ou arraste uma imagem para cá"
        self.view.cropChanged.connect(self._crop_changed)
        cv.addWidget(self.view, 1)
        self.split.addWidget(center)

        # ---- ajustes
        side = QFrame()
        side.setObjectName("Side")
        side.setMinimumWidth(240)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(8, 8, 8, 8)
        self.panel = AdjustmentPanel()
        self.panel.changed.connect(self._params_changed)
        self.panel.autoRequested.connect(self.auto_enhance)
        sl.addWidget(self.panel, 1)
        smart_row = QHBoxLayout()
        sr = QPushButton("Super resolução")
        sr.setToolTip("Amplia 2× e abre no Editor")
        sr.clicked.connect(self.super_res)
        bg = QPushButton("Remover fundo")
        bg.setToolTip("Recorta o objeto e abre no Editor")
        bg.clicked.connect(self.remove_bg)
        smart_row.addWidget(sr)
        smart_row.addWidget(bg)
        sl.addLayout(smart_row)
        row = QHBoxLayout()
        ed = QPushButton("Abrir no Editor")
        ed.clicked.connect(self.to_editor)
        ex = QPushButton("  Exportar…")
        ex.setIcon(theme.icon("export", 18, "white"))
        ex.setObjectName("Primary")
        ex.clicked.connect(self.export_current)
        row.addWidget(ed)
        row.addWidget(ex, 1)
        sl.addLayout(row)
        self.split.addWidget(side)
        self.split.setStretchFactor(1, 1)
        self.split.restore([250, 900, 340])

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._render)
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.timeout.connect(self._save_edit)
        self.setAcceptDrops(True)

    # ------------------------------------------------------------ biblioteca
    def choose_folder(self):
        d = QFileDialog.getExistingDirectory(self, "Pasta de fotos", self.folder or self.main.last_dir())
        if d:
            self.load_folder(d)

    def load_folder(self, folder):
        self.folder = folder
        self.main.settings.setValue("photos/folder", folder)
        files = library.list_images(folder)
        self.folder_lab.setText("%s — %d foto(s)" % (folder, len(files)))
        self.grid.clear()
        ph = QPixmap(92, 92)
        ph.fill(QColor(theme.colors()["panel2"]))
        self._items = {}
        for p in files:
            it = QListWidgetItem(QIcon(ph), os.path.basename(p)[:18])
            it.setData(Qt.UserRole, p)
            it.setToolTip(p)
            self._mark(it)
            self.grid.addItem(it)
            self._items[p] = it
        self._apply_filter()
        # miniaturas em lotes, em segundo plano
        chunks = [files[i:i + 24] for i in range(0, len(files), 24)]

        def next_chunk():
            if not chunks:
                return
            c = chunks.pop(0)

            def done(res):
                for p, arr in res:
                    it = self._items.get(p)
                    if it is not None and arr is not None:
                        try:
                            it.setIcon(QIcon(np_to_pixmap(arr)))
                        except RuntimeError:
                            return
                next_chunk()
            run_async(self, _thumbs, done, c, on_fail=lambda m: None)
        next_chunk()
        if files and self.path not in files:
            self.grid.setCurrentRow(0)

    def _mark(self, it):
        p = it.data(Qt.UserRole)
        edited = library.has_edit(p)
        base = os.path.basename(p)[:18]
        it.setText(("✦ " if edited else "") + base)

    def _apply_filter(self):
        mode = self.filter.currentIndex()
        for i in range(self.grid.count()):
            it = self.grid.item(i)
            e = library.has_edit(it.data(Qt.UserRole))
            it.setHidden((mode == 1 and not e) or (mode == 2 and e))

    def _grid_current(self, cur, prev):
        if cur is not None:
            self.open_path(cur.data(Qt.UserRole))

    def open_file_dialog(self):
        from ..core import formats
        p, _ = QFileDialog.getOpenFileName(self, "Abrir foto", self.main.last_dir(), formats.open_filter(False))
        if p:
            self.main.set_last_dir(p)
            self.open_path(p)

    def open_path(self, path):
        self._flush_save()
        try:
            img = load_image(path)
        except Exception as e:
            QMessageBox.warning(self, "Fotos", "Não foi possível abrir:\n%s" % e)
            return
        self.path = path
        self.exif = img.info.get("exif")
        self.full = pil_to_np(img)
        params, _meta = library.load_edit(path)
        self._set_image(params, os.path.basename(path) + "   ·   %d × %d" % (img.width, img.height))
        self.main.add_recent(path)

    def open_array(self, arr, name="Imagem do Editor"):
        self._flush_save()
        self.path = None
        self.full = arr
        self._set_image(A.default_params(), name)
        self.main.switch_mode("photos")

    def _set_image(self, params, label):
        self.base = fit_preview(self.full, 1400)
        self.params = params
        self.panel.set_params(params)
        self.name_lab.setText(label)
        self.view.set_before(A.geometry(self.base, params))
        self.view.set_image(None)
        self.view.fit()
        self._render()

    def step(self, d):
        r = self.grid.currentRow()
        n = self.grid.count()
        i = r + d
        while 0 <= i < n and self.grid.item(i).isHidden():
            i += d
        if 0 <= i < n:
            self.grid.setCurrentRow(i)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Left:
            self.step(-1)
        elif e.key() == Qt.Key_Right:
            self.step(1)
        elif e.key() == Qt.Key_Backslash:
            self.cmp_btn.toggle()
        else:
            super().keyPressEvent(e)

    # ------------------------------------------------------------ arrastar e soltar
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        urls = [u.toLocalFile() for u in e.mimeData().urls()]
        if urls:
            p = urls[0]
            if os.path.isdir(p):
                self.load_folder(p)
            else:
                self.open_path(p)

    # ------------------------------------------------------------ renderização
    def _params_changed(self, p):
        self.params = p
        self._timer.start(60)
        self._save_timer.start(800)

    def _render(self):
        if self.base is None:
            return
        if self._worker is not None:
            self._pending = True
            return
        params = copy.deepcopy(self.params)
        cropping = self.crop_btn.isChecked()
        if cropping:
            params["crop"] = None
        base = self.base

        def done(arr):
            self._worker = None
            self.view.set_image(arr)
            if not cropping:
                self.view.set_before(A.geometry(base, self.params))
            try:
                self.panel.histogram.set_data(A.histogram(arr[::4, ::4]))
            except Exception:
                pass
            if self._pending:
                self._pending = False
                self._render()
        self._worker = run_async(self, A.apply, done, base, params)

    def _save_edit(self):
        if self.path:
            library.save_edit(self.path, self.params)
            it = getattr(self, "_items", {}).get(self.path)
            if it is not None:
                self._mark(it)

    def _flush_save(self):
        if self._save_timer.isActive():
            self._save_timer.stop()
            self._save_edit()

    # ------------------------------------------------------------ ferramentas
    def auto_enhance(self):
        if self.base is None:
            return
        g = A.geometry(self.base, self.params)
        sug = smart.auto_enhance(g)
        p = A.default_params()
        for k in ("rotate", "rot90", "flip_h", "flip_v", "crop"):
            p[k] = self.params[k]
        p.update(sug)
        self.panel.set_params(p, emit=True)
        self.main.toast("Foto aprimorada automaticamente — ajuste à vontade")

    def _compare(self, on):
        self.view.compare = on
        self.view.update()

    def _crop_mode(self, on):
        self.crop_bar.setVisible(on)
        self.view.crop_mode = on
        if on:
            self.view.crop = list(self.params.get("crop") or [0, 0, 1, 1])
            self.straight.blockSignals(True)
            self.straight.setValue(int(round(self.params.get("rotate", 0) * 10)))
            self.straight.blockSignals(False)
            self._straight_label()
        self._render()

    def _crop_changed(self, c):
        self.params["crop"] = None if c == [0, 0, 1, 1] else [round(v, 4) for v in c]
        self.panel.params["crop"] = self.params["crop"]
        self._save_timer.start(800)

    def _aspect(self):
        v = self.aspect.currentData()
        if v == "orig" and self.base is not None:
            v = self.base.shape[1] / float(self.base.shape[0])
        self.view.crop_aspect = v
        if v and self.view.pix:
            x0, y0, x1, y1 = self.view.crop
            pw, ph = self.view.pix.width(), self.view.pix.height()
            w = (x1 - x0) * pw
            h = w / v
            if h > (1 - y0) * ph:
                h = (1 - y0) * ph
                w = h * v
            self.view.crop = [x0, y0, x0 + w / pw, y0 + h / ph]
            self._crop_changed(self.view.crop)
            self.view.update()

    def _straight_label(self):
        self.straight_lab.setText(("%.1f°" % (self.straight.value() / 10.0)).replace(".", ","))

    def _straight(self, v):
        self._straight_label()
        self.params["rotate"] = v / 10.0
        self.panel.params["rotate"] = v / 10.0
        self._timer.start(60)
        self._save_timer.start(800)

    def auto_straighten(self):
        if self.base is not None:
            ang = smart.auto_straighten_angle(self.base)
            self.straight.setValue(int(round(ang * 10)))

    def reset_crop(self):
        self.view.crop = [0, 0, 1, 1]
        self.straight.setValue(0)
        self._crop_changed([0, 0, 1, 1])
        self.view.update()

    def rotate90(self):
        if self.full is None:
            return
        self.params["rot90"] = (int(self.params.get("rot90", 0)) + 1) % 4
        self.params["crop"] = None
        self.panel.params.update({"rot90": self.params["rot90"], "crop": None})
        self.view.fit()
        self._render()
        self._save_timer.start(800)

    def flip(self):
        self.params["flip_h"] = not self.params.get("flip_h")
        self.panel.params["flip_h"] = self.params["flip_h"]
        self._render()
        self._save_timer.start(800)

    def full_result(self):
        return A.apply(self.full, self.params)

    def to_editor(self):
        if self.full is None:
            return
        name = os.path.basename(self.path) if self.path else "Foto"
        run_async(self, self.full_result, lambda arr: self.openInEditor.emit(arr, name), status="Revelando a foto…")

    def super_res(self):
        if self.full is None:
            return
        name = "Ampliada – " + (os.path.basename(self.path) if self.path else "foto")
        run_async(self, lambda: smart.super_resolution(self.full_result(), 2),
                  lambda arr: self.openInEditor.emit(arr, name), status="Super resolução…")

    def remove_bg(self):
        if self.full is None:
            return
        name = "Recorte – " + (os.path.basename(self.path) if self.path else "foto")
        run_async(self, lambda: smart.remove_background(self.full_result()),
                  lambda arr: self.openInEditor.emit(arr, name), status="Removendo fundo…")

    def export_current(self):
        if self.full is None:
            return
        base = os.path.splitext(os.path.basename(self.path or "foto"))[0] + "-editada.jpg"
        from ..core import formats
        flt_all = ";;".join("%s (*.%s)" % (d, e) for _i, d, e, _b, _a in formats.export_formats() if e not in ("psd", "ora", "svg", "ico"))
        path, flt = QFileDialog.getSaveFileName(self, "Exportar foto", os.path.join(self.main.last_dir(), base), flt_all)
        if not path:
            return
        if "." not in os.path.basename(path):
            path += ".jpg"
        self.main.set_last_dir(path)
        exif = getattr(self, "exif", None)
        run_async(self, lambda: save_image(self.full_result(), path, 92, exif=exif),
                  lambda _: self.main.toast("Exportada: " + os.path.basename(path)), status="Exportando…")

    def export_svg(self):
        if self.full is None:
            return
        from .dialogs import VectorizeDialog
        name = os.path.splitext(os.path.basename(self.path or "foto"))[0]
        arr = A.apply(self.base, self.params)
        VectorizeDialog(self, lambda: self.full_result() if self.full.shape[0] * self.full.shape[1] < 9e6 else arr,
                        None, name).exec_()

    def selected_paths(self):
        return [it.data(Qt.UserRole) for it in self.grid.selectedItems()]

    def sync_selected(self):
        sel = [p for p in self.selected_paths() if p != self.path]
        if not sel:
            QMessageBox.information(self, "Sincronizar", "Selecione outras fotos na biblioteca (Ctrl+clique).")
            return
        for p in sel:
            q = copy.deepcopy(self.params)
            q["crop"] = None
            q["rotate"] = 0
            q["rot90"] = 0
            library.save_edit(p, q)
            if p in self._items:
                self._mark(self._items[p])
        self.main.toast("Ajustes aplicados a %d foto(s)" % len(sel))

    def batch_export(self):
        files = self.selected_paths()
        if not files and self.folder:
            files = [self.grid.item(i).data(Qt.UserRole) for i in range(self.grid.count()) if not self.grid.item(i).isHidden()]
        if not files:
            QMessageBox.information(self, "Lote", "Escolha uma pasta e selecione as fotos.")
            return
        dlg = BatchDialog(len(files), self)
        cur = copy.deepcopy(self.params)

        def start():
            dlg.bb.button(QDialogButtonBox.Ok).setEnabled(False)
            dlg.bar.setVisible(True)
            dlg.bar.setRange(0, len(files))
            use_cur = dlg.cur.isChecked()
            pf = (lambda p: cur) if use_cur else (lambda p: library.load_edit(p)[0])
            w = Worker(library.export_batch, files, dlg.folder, pf, dlg.ext(), dlg.q.value(), dlg.max_side())
            w.kw["progress"] = lambda i, n, f: w.progress.emit(i, n, f)
            w.kw["cancelled"] = w.cancelled
            w.progress.connect(lambda i, n, f: dlg.bar.setValue(i))

            def fin(outs):
                errs = [o for o in outs if o.startswith("ERRO")]
                dlg.bb.button(QDialogButtonBox.Cancel).setText("Concluído")
                self.main.toast("%d foto(s) exportada(s)%s" % (len(outs) - len(errs), (", %d erro(s)" % len(errs)) if errs else ""))
            w.done.connect(fin)
            dlg.rejected.connect(w.cancel)
            self._batch_worker = w
            w.start()
        dlg.bb.accepted.connect(start)
        dlg.bb.rejected.connect(dlg.reject)
        dlg.exec_()

    # ------------------------------------------------------------ assistente
    def execute_actions(self, acts, report=None):
        """No modo Fotos, ajustes e looks entram na edição não destrutiva da foto."""
        from ..core import presets as P
        rest = []
        p = copy.deepcopy(self.params)
        changed = False
        for a in acts:
            k = a.get("action")
            if k == "adjust" and self.full is not None:
                for key, v in a["params"].items():
                    if key == "hsl":
                        for c, vals in v.items():
                            cur = p["hsl"].get(c, [0, 0, 0])
                            p["hsl"][c] = [max(-100, min(100, x + y)) for x, y in zip(cur, vals)]
                    elif key in p and isinstance(p[key], (int, float)):
                        lo, hi = next(((lo, hi) for kk, _l, lo, hi, _d, _s in A.SLIDERS if kk == key), (-100, 100))
                        p[key] = max(lo, min(hi, p[key] + v))
                changed = True
            elif k == "look" and self.full is not None:
                q = P.preset_params(a["name"])
                for g in ("rotate", "rot90", "flip_h", "flip_v", "crop"):
                    q[g] = p[g]
                p = q
                changed = True
            elif k == "tool" and a.get("name") == "enhance" and self.base is not None:
                sug = smart.auto_enhance(A.geometry(self.base, p))
                for kk, v in sug.items():
                    p[kk] = v
                changed = True
            elif k == "tool" and a.get("name") == "rotate":
                p["rot90"] = (p.get("rot90", 0) + (1 if a.get("degrees", 90) > 0 else 3)) % 4
                changed = True
            elif k == "tool" and a.get("name") == "flip":
                p["flip_h"] = not p.get("flip_h")
                changed = True
            elif k == "tool" and a.get("name") == "straighten" and self.base is not None:
                p["rotate"] = smart.auto_straighten_angle(self.base)
                changed = True
            elif k == "tool" and a.get("name") == "export":
                self.export_current()
            else:
                rest.append(a)
        if changed:
            self.panel.set_params(p, emit=True)
        if rest:
            if any(r.get("action") in ("generate", "note") for r in rest):
                for r in rest:
                    if r.get("action") in ("generate", "note"):
                        self.main.dispatch_global(r)
                rest = [r for r in rest if r.get("action") not in ("generate", "note")]
            if rest and self.full is not None:
                # recortes, efeitos e ampliações continuam no Editor, com a foto revelada
                name = os.path.basename(self.path) if self.path else "Foto"
                editor = self.main.editor

                def go(arr):
                    self.openInEditor.emit(arr, name)
                    editor.execute_actions(rest, report)
                run_async(self, self.full_result, go, status="Revelando a foto…")
                return
        if report:
            report()

    # ------------------------------------------------------------ menus
    def build_menus(self, menubar):
        m = self.main
        f = menubar.addMenu("&Arquivo")
        m.act(f, "Escolher pasta de fotos…", self.choose_folder, "Ctrl+Shift+O", "open")
        m.act(f, "Abrir foto…", self.open_file_dialog, "Ctrl+O", "image")
        m.recent_menu(f)
        f.addSeparator()
        m.act(f, "Exportar foto…", self.export_current, "Ctrl+E", "export")
        m.act(f, "Exportar em lote…", self.batch_export, "Ctrl+Shift+E", "batch")
        m.act(f, "Exportar como SVG (vetorizado)…", self.export_svg, None, "pen")
        m.act(f, "Abrir no Editor", self.to_editor, "Ctrl+Return", "editor")
        f.addSeparator()
        m.act(f, "Sair", m.close, "Ctrl+Q")
        e = menubar.addMenu("&Editar")
        m.act(e, "Aprimorar automaticamente", self.auto_enhance, "Ctrl+Shift+A", "magic")
        m.act(e, "Copiar ajustes", self.panel.copy_params, "Ctrl+Shift+C", "copy")
        m.act(e, "Colar ajustes", self.panel.paste_params, "Ctrl+Shift+V")
        m.act(e, "Redefinir ajustes", self.panel.reset, "Ctrl+R")
        m.act(e, "Sincronizar com selecionadas", self.sync_selected)
        e.addSeparator()
        m.act(e, "Recortar e endireitar", lambda: self.crop_btn.toggle(), "C", "crop")
        m.act(e, "Girar 90°", self.rotate90, "Ctrl+]", "rotate")
        m.act(e, "Espelhar", self.flip, None, "flip")
        v = menubar.addMenu("E&xibir")
        m.act(v, "Comparar antes/depois", lambda: self.cmp_btn.toggle(), "\\", "compare")
        m.act(v, "Ajustar à janela", self.view.fit, "Ctrl+0", "fit")
        m.act(v, "Tamanho real", self.view.actual, "Ctrl+1")
        m.act(v, "Foto anterior  (←)", lambda: self.step(-1))
        m.act(v, "Próxima foto  (→)", lambda: self.step(1))
        m.view_menu_common(v)
