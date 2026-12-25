"""Teste de interface (sem tela): percorre os quatro modos e salva capturas."""
import os, sys, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt, QPoint, QPointF
from PyQt5.QtGui import QColor, QFont
from PyQt5.QtTest import QTest

OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/plt/shots"
os.makedirs(OUT, exist_ok=True)
app = QApplication(sys.argv)
from pixellab.ui import accel
GL = accel.init(None)
print("aceleração:", GL.get("enabled"), GL.get("renderer"))
from pixellab.ui import common
from pixellab.ui.mainwindow import MainWindow
from pixellab.core import generate as G, imaging

def wait(ms=200, until_idle=True, limit=60):
    t = time.time()
    while True:
        app.processEvents()
        QTest.qWait(30)
        if (time.time() - t) * 1000 > ms and (not until_idle or not common._running):
            break
        if time.time() - t > limit:
            raise SystemExit("timeout aguardando tarefas")

from PyQt5.QtGui import QMouseEvent
from PyQt5.QtCore import QEvent

def move(widget, pos, mods=Qt.NoModifier):
    ev = QMouseEvent(QEvent.MouseMove, QPointF(pos), Qt.NoButton, Qt.LeftButton, mods)
    QApplication.sendEvent(widget, ev)

def shot(w, name):
    wait(150)
    w.grab().save(os.path.join(OUT, name))

# fotos de exemplo
pdir = "/tmp/plt/photos"
prompts = ["pôr do sol nas montanhas com floresta", "noite estrelada sobre o mar com lua",
           "campo de flores na primavera", "deserto com dunas ao entardecer", "montanhas com neve ao amanhecer"]
for i, p in enumerate(prompts):
    fn = os.path.join(pdir, "foto%02d.jpg" % i)
    if not os.path.exists(fn):
        imaging.save_image(G.generate_local(p, "photo", (1200, 800)), fn)

# imagem com texto e logomarca (usa a do conjunto sintético, se existir)
TEXT_IMG = "/home/claude/synth/005.png"
if not os.path.exists(TEXT_IMG):
    from PIL import ImageDraw, ImageFont
    TEXT_IMG = os.path.join(os.path.dirname(pdir), "texto.png")
    im = imaging.load_image(os.path.join(pdir, "foto02.jpg")).convert("RGB")
    dr = ImageDraw.Draw(im)
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 90)
    except Exception:
        font = ImageFont.load_default()
    dr.text((80, 60), "Sale 50%", fill=(255, 255, 255), font=font)
    dr.polygon([(90, 700), (150, 600), (210, 700)], fill=(230, 230, 40))
    dr.text((230, 610), "BRASIL", fill=(230, 230, 40), font=font)
    im.save(TEXT_IMG)
PHOTO = "/home/claude/testimgs/fruits.jpg"
if not os.path.exists(PHOTO):
    PHOTO = os.path.join(pdir, "foto01.jpg")

w = MainWindow(); w.resize(1440, 900); w.show(); wait(300)
w.switch_mode("home"); shot(w, "01-inicio.png")

# ---------------- Editor
ed = w.editor
w.switch_mode("editor")
assert ed.open_path(os.path.join(pdir, "foto00.jpg"))
wait()
c = ed.canvas
doc = ed.doc
assert doc.width == 1200
# pincel
ed.set_tool("brush"); c.opts["size"] = 30
o = c.origin(); s = c.scale()
def spt(x, y): return QPoint(int(o.x() + x * s), int(o.y() + y * s))
QTest.mousePress(c, Qt.LeftButton, Qt.NoModifier, spt(100, 100))
for k in range(1, 20):
    move(c, spt(100 + k * 20, 100 + k * 5))
QTest.mouseRelease(c, Qt.LeftButton, Qt.NoModifier, spt(480, 195))
wait()
assert doc.can_undo(), "pincel não registrou histórico"
# forma em nova camada
ed.set_tool("shape"); c.opts["shape"] = "star"; c.fg = QColor("#ffcc00")
QTest.mousePress(c, Qt.LeftButton, Qt.NoModifier, spt(800, 120))
move(c, spt(950, 260))
QTest.mouseRelease(c, Qt.LeftButton, Qt.NoModifier, spt(950, 260))
wait()
assert len(doc.layers) == 2, len(doc.layers)
f = QFont(); f.setPixelSize(72); f.setBold(True)
c.place_text(80, 620, "PixelLab", f, QColor("white"))
assert len(doc.layers) == 3
# seleção retangular + efeito na seleção
doc.active = 0
ed.set_tool("rect_sel")
QTest.mousePress(c, Qt.LeftButton, Qt.NoModifier, spt(600, 400))
move(c, spt(1100, 750))
QTest.mouseRelease(c, Qt.LeftButton, Qt.NoModifier, spt(1100, 750))
wait()
assert c.selection is not None and c.selection.sum() > 1000
ed.apply_effect("watercolor"); wait()
# ajustes: pré-visualizar e aplicar
ed.side_tabs.setCurrentIndex(1)
ed.adjust.set_params({"vibrance": 40, "contrast": 20}, emit=True); wait(400)
assert c.preview is not None, "sem pré-visualização"
ed.commit_adjust(); wait()
ed.deselect()
# varinha + balde
ed.set_tool("wand"); c.opts["tolerance"] = 15
QTest.mousePress(c, Qt.LeftButton, Qt.NoModifier, spt(50, 50)); QTest.mouseRelease(c, Qt.LeftButton, Qt.NoModifier, spt(50, 50)); wait()
assert c.selection is not None
ed.deselect()
# reparo
ed.set_tool("heal"); c.opts["size"] = 40
QTest.mousePress(c, Qt.LeftButton, Qt.NoModifier, spt(200, 140))
move(c, spt(300, 160)); QTest.mouseRelease(c, Qt.LeftButton, Qt.NoModifier, spt(300, 160)); wait()
# IA
ed.smart_palette(); wait()
n_hist = len(doc.history_labels())
doc.undo(); doc.redo(); assert len(doc.history_labels()) == n_hist
doc.active = 2
ed.layers.refresh()
ed.set_tool("brush"); c.cursor_pos = QPointF(700, 450)
ed.side_tabs.setCurrentIndex(0)
shot(w, "02-editor.png")
ed.side_tabs.setCurrentIndex(3); shot(w, "03-editor-ia.png"); ed.side_tabs.setCurrentIndex(0)
proj = "/tmp/plt/teste.plab"
doc.save_project(proj)
from pixellab.core.document import Document
d2 = Document.load_project(proj); assert len(d2.layers) == 3
# remover fundo em novo doc
ed.open_path(os.path.join(pdir, "foto02.jpg")); wait()
ed.smart_superres(2); wait(); assert ed.doc.width == 2400
ed.doc.undo(); assert ed.doc.width == 1200
ed.smart_remove_bg(ask=False); wait()
assert ed.doc.current.mask is not None, "remover fundo deveria criar máscara"
ed.set_mask_edit(True); ed.set_tool("eraser"); c.opts["size"] = 60
o = c.origin(); s = c.scale()
QTest.mousePress(c, Qt.LeftButton, Qt.NoModifier, QPoint(int(o.x() + 100 * s), int(o.y() + 100 * s)))
move(c, QPoint(int(o.x() + 300 * s), int(o.y() + 120 * s)))
QTest.mouseRelease(c, Qt.LeftButton, Qt.NoModifier, QPoint(int(o.x() + 300 * s), int(o.y() + 120 * s))); wait()
ed.set_mask_edit(False)
shot(w, "03b-editor-mascara.png")
# remover textos e logomarcas (imagem com texto sintético)
ed.open_path(TEXT_IMG); wait()
from pixellab.ui.dialogs import TextRemoveDialog, VectorizeDialog, EffectDialog
from pixellab.core.ai import textremove
if textremove.available():                  # precisa do modelo PP-OCRv3 (pacote pixellab-ia)
    td = TextRemoveDialog(ed); td.show(); wait(600)
    assert c.selection is not None, "detecção de texto não marcou nada"
    shot(w, "09-editor-remover-texto.png")
    td.remove(); wait(); td.close()
    assert c.selection is None
else:
    print("(sem o modelo de textos: teste de remoção de textos pulado)")
ed.open_path(PHOTO); wait()
eff = EffectDialog(ed, "watercolor"); eff.show(); wait(500)
assert c.preview is not None
shot(w, "10-editor-efeito-ao-vivo.png")
eff.accept(); wait()
vd = VectorizeDialog(ed, lambda: ed.doc.flatten(), None, "teste"); vd.show(); wait(800)
vd.grab().save(os.path.join(OUT, "11-vetorizar.png")); vd.accept()
# formatos: abrir PSD com camadas, diálogo de exportação, exportar PSD/ORA/TIFF 16 bits
from pixellab.core import formats
from pixellab.core.document import Document
_d = Document.from_image(imaging.load_image(PHOTO), "Fundo é foto")
_l = np.zeros_like(_d.layers[0].pixels); _l[40:200, 60:300] = (10, 200, 80, 180)
_d.add_layer(_l, "Verde ção"); _d.layers[-1].blend = "screen"; _d.layers[-1].opacity = 0.5
_d.add_layer(np.zeros_like(_l), "Oculta"); _d.layers[-1].visible = False
formats.write_psd("/tmp/plt/camadas.psd", _d.export_layers())
ed.open_path("/tmp/plt/camadas.psd"); wait()
assert [l.name for l in ed.doc.layers] == ["Fundo é foto", "Verde ção", "Oculta"], [l.name for l in ed.doc.layers]
assert ed.doc.layers[1].blend == "screen" and abs(ed.doc.layers[1].opacity - 0.5) < 0.01 and not ed.doc.layers[2].visible
from pixellab.ui.editor import ExportDialog
xd = ExportDialog(ed); xd.show()
xd.fmt.setCurrentIndex([e[2] for e in formats.export_formats()].index("psd")); wait(100)
xd.grab().save(os.path.join(OUT, "11b-exportar.png")); xd.reject()
for ext, kw in (("psd", {}), ("ora", {}), ("tif", {"bits": 16})):
    layered = ext in ("psd", "ora")
    imaging.save_image(None if layered else ed.doc.flatten(), "/tmp/plt/gui-export." + ext, 92, kw.get("bits", 8), None,
                       ed.doc.export_layers() if layered else None)
    if layered:
        assert len(formats.load_layers("/tmp/plt/gui-export." + ext)[2]) == len(ed.doc.layers)
ed.open_path(PHOTO); wait()
# assistente
w.run_actions([{"action": "adjust", "params": {"temperature": 20}}, {"action": "effect", "id": "vignette", "params": {}}]); wait()
from pixellab.ui.prefs import PrefsDialog
pd = PrefsDialog(w); pd.show(); wait(200); pd.grab().save(os.path.join(OUT, "12-preferencias.png")); pd.reject()
from pixellab.ui.assistant_ui import AssistantDialog
ad = AssistantDialog(w); ad.show(); ad.input.setText("aumente o contraste e aplique a vinheta"); ad.run(); wait(600)
ad.grab().save(os.path.join(OUT, "13-assistente.png")); ad.close()
# crop
ed.set_tool("crop")
c.crop_rect = [50, 50, 450, 400]; c.apply_crop(); assert ed.doc.width == 400, ed.doc.width
print("editor ok")

# ---------------- Fotos
ph = w.photos
w.switch_mode("photos")
ph.load_folder(pdir); wait(800)
assert ph.grid.count() == 5
ph.grid.setCurrentRow(1); wait(300)
ph.auto_enhance(); wait(400)
ph.panel.set_params(dict(ph.params, **{"vibrance": 30, "vignette": 30}), emit=True); wait(500)
ph.cmp_btn.setChecked(True); ph.view.split = 0.45; wait(300)
shot(w, "04-fotos.png")
ph.cmp_btn.setChecked(False)
ph.crop_btn.setChecked(True); wait(300)
ph.aspect.setCurrentIndex(2); ph.straight.setValue(35); wait(400)
shot(w, "05-fotos-recorte.png")
ph.crop_btn.setChecked(False); wait(300)
ph._flush_save()
from pixellab.core import library
p, _ = library.load_edit(os.path.join(pdir, "foto01.jpg"))
assert p["vibrance"] == 30 and p["crop"] is not None, p
ph.rotate90(); wait(300)
outs = library.export_batch([os.path.join(pdir, f) for f in sorted(os.listdir(pdir))], "/tmp/plt/export",
                            lambda f: library.load_edit(f)[0], "jpg", 85, 800)
assert all(os.path.exists(o) for o in outs), outs
print("fotos ok", len(outs))

# ---------------- Quadro
bd = w.board
w.switch_mode("board"); wait(300)
from pixellab.core.imaging import np_to_qimage, load_image, pil_to_np
img = bd.add_image(np_to_qimage(pil_to_np(load_image(os.path.join(pdir, "foto03.jpg")))), QPointF(700, 120))
img.set_size(img.size * 0.6)
from pixellab.ui.board import BoxItem
items = [i for i in bd.scene.items() if isinstance(i, BoxItem)]
bd.scene.add_connector(items[0], img, "#ff5c8a")
for k, (kind, col, txt, x, y) in enumerate([("star", "#ffd54f", "Ideia!", 40, 330), ("diamond", "#80deea", "Decisão", 300, 480),
                                           ("cloud", "#e1bee7", "Sonhos", -260, 120), ("heart", "#ff8a80", "", -250, 330)]):
    b = BoxItem(kind, (170, 130), col, text=txt); b.setPos(x, y); b.setZValue(10 + k); bd.scene.addItem(b)
bd.scene.changed_by_user()
bd.scene.clearSelection(); img.setSelected(True)
bd.fit_all(); wait(300)
shot(w, "06-quadro.png")
n = len(bd.scene.to_json()["items"])
bd.delete_selected(); assert len(bd.scene.to_json()["items"]) == n - 1
bd.undo(); assert len(bd.scene.to_json()["items"]) == n
bd.save_board()
pi = bd.render_image(); assert pi is not None and pi.width() > 100
print("quadro ok", n, "itens")

# ---------------- Criar
cr = w.create
w.switch_mode("create")
wait(600)
cr.prompt.setPlainText("noite estrelada sobre o mar com lua")
cr._set_style("watercolor"); cr.style_btns["watercolor"].setChecked(True)
cr.generate(); wait(500)
assert len(cr.results) == 4
cr.strip.setCurrentRow(0)
shot(w, "07-criar.png")
print("criar ok")

# tema claro
w.toggle_theme(); w.switch_mode("editor"); ed.set_tool("brush"); wait(200)
shot(w, "08-editor-claro.png")
w.toggle_theme()
for d in ed.docs: d.dirty = False
w.close()
print("TUDO OK")
